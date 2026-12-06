#import <UIKit/UIKit.h>
#import <Metal/Metal.h>
#include <stdio.h>
#include <unistd.h>

extern int vk_smoke_main(int argc, char **argv);

@interface TestViewController : UIViewController
@property (nonatomic, strong) UITextView *logView;
@property (nonatomic, strong) dispatch_source_t readSource;
@property (nonatomic, assign) int pipeReadFd;
@end

@implementation TestViewController

- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = [UIColor colorWithRed:0.06 green:0.06 blue:0.08 alpha:1.0];

    UIButton *runBtn = [UIButton buttonWithType:UIButtonTypeSystem];
    [runBtn setTitle:@"Re-run Test" forState:UIControlStateNormal];
    runBtn.titleLabel.font = [UIFont boldSystemFontOfSize:16];
    [runBtn addTarget:self action:@selector(runTest) forControlEvents:UIControlEventTouchUpInside];

    UIButton *copyBtn = [UIButton buttonWithType:UIButtonTypeSystem];
    [copyBtn setTitle:@"Copy Log" forState:UIControlStateNormal];
    copyBtn.titleLabel.font = [UIFont boldSystemFontOfSize:16];
    [copyBtn addTarget:self action:@selector(copyLog) forControlEvents:UIControlEventTouchUpInside];

    UIStackView *bar = [[UIStackView alloc] initWithArrangedSubviews:@[runBtn, copyBtn]];
    bar.axis = UILayoutConstraintAxisHorizontal;
    bar.distribution = UIStackViewDistributionFillEqually;
    bar.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:bar];

    self.logView = [[UITextView alloc] init];
    self.logView.editable = NO;
    self.logView.backgroundColor = [UIColor blackColor];
    self.logView.textColor = [UIColor colorWithRed:0.25 green:0.95 blue:0.45 alpha:1.0];
    self.logView.font = [UIFont monospacedSystemFontOfSize:12 weight:UIFontWeightRegular];
    self.logView.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:self.logView];

    UILayoutGuide *safe = self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [bar.topAnchor constraintEqualToAnchor:safe.topAnchor constant:8],
        [bar.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:12],
        [bar.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-12],
        [bar.heightAnchor constraintEqualToConstant:40],

        [self.logView.topAnchor constraintEqualToAnchor:bar.bottomAnchor constant:8],
        [self.logView.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:8],
        [self.logView.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-8],
        [self.logView.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor constant:-8],
    ]];

    [self setupLogRedirect];
    [self runTest];
}

- (void)setupLogRedirect {
    int pfd[2];
    if (pipe(pfd) != 0) return;
    self.pipeReadFd = pfd[0];
    dup2(pfd[1], STDOUT_FILENO);
    dup2(pfd[1], STDERR_FILENO);
    close(pfd[1]);
    setvbuf(stdout, NULL, _IONBF, 0);
    setvbuf(stderr, NULL, _IONBF, 0);

    self.readSource = dispatch_source_create(DISPATCH_SOURCE_TYPE_READ, pfd[0], 0,
                                             dispatch_get_global_queue(QOS_CLASS_UTILITY, 0));
    __weak typeof(self) weakSelf = self;
    dispatch_source_set_event_handler(self.readSource, ^{
        char buf[4096];
        ssize_t n = read(weakSelf.pipeReadFd, buf, sizeof(buf) - 1);
        if (n > 0) {
            buf[n] = '\0';
            NSString *chunk = [NSString stringWithUTF8String:buf];
            if (!chunk) chunk = [[NSString alloc] initWithBytes:buf length:n encoding:NSISOLatin1StringEncoding];
            dispatch_async(dispatch_get_main_queue(), ^{
                weakSelf.logView.text = [weakSelf.logView.text stringByAppendingString:chunk];
                NSRange bottom = NSMakeRange(weakSelf.logView.text.length, 0);
                [weakSelf.logView scrollRangeToVisible:bottom];
            });
        }
    });
    dispatch_resume(self.readSource);
}

- (void)copyLog {
    [UIPasteboard generalPasteboard].string = self.logView.text ?: @"";
}

- (void)runTest {
    self.logView.text = @"";
    NSString *dylibPath = [[[NSBundle mainBundle] privateFrameworksPath]
                           stringByAppendingPathComponent:@"libvulkan_kosmickrisp.dylib"];

    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        printf("=== Direct Metal Probe ===\n");
        id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
        printf("MTLDevice      : %s\n", dev ? dev.name.UTF8String : "(null)");
        if (dev) {
            printf("Metal3         : %d\n", [dev supportsFamily:MTLGPUFamilyMetal3]);
            printf("Apple5 (A12)   : %d\n", [dev supportsFamily:MTLGPUFamilyApple5]);
            printf("Apple6 (A13)   : %d\n", [dev supportsFamily:MTLGPUFamilyApple6]);
            printf("Apple7 (A14/M1): %d\n", [dev supportsFamily:MTLGPUFamilyApple7]);
            printf("ArgBuf Tier    : %ld\n", (long)dev.argumentBuffersSupport);
            if (@available(iOS 17.0, *)) {
                printf("Architecture   : %s\n", dev.architecture.name.UTF8String);
            }
        }
        printf("\n");

        char *argv_arr[2] = { "vk_smoke_test", (char *)dylibPath.UTF8String };
        int rc = vk_smoke_main(2, argv_arr);
        printf("\n=== Exit code: %d ===\n", rc);
    });
}

@end

@interface AppDelegate : UIResponder <UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation AppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    self.window = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.rootViewController = [[TestViewController alloc] init];
    [self.window makeKeyAndVisible];
    return YES;
}
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([AppDelegate class]));
    }
}