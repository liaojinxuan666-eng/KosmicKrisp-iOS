#import <UIKit/UIKit.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#include <stdio.h>
#include <unistd.h>

extern int vk_smoke_main(int argc, char **argv);
extern int vk_tri_init(const char *icd_path, void *ca_metal_layer, uint32_t width, uint32_t height);
extern int vk_tri_draw_frame(float angle);

@interface MetalHostView : UIView
@end

@implementation MetalHostView
+ (Class)layerClass {
    return [CAMetalLayer class];
}
@end

@interface TestViewController : UIViewController
@property (nonatomic, strong) MetalHostView *metalView;
@property (nonatomic, strong) UILabel *fpsLabel;
@property (nonatomic, strong) UITextView *logView;
@property (nonatomic, strong) CADisplayLink *displayLink;
@property (nonatomic, strong) dispatch_source_t readSource;
@property (nonatomic, assign) int pipeReadFd;
@property (nonatomic, assign) float angle;
@property (nonatomic, assign) CFTimeInterval lastFpsTime;
@property (nonatomic, assign) int frameCount;
@property (nonatomic, assign) BOOL started;
@end

@implementation TestViewController

- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = [UIColor colorWithRed:0.06 green:0.06 blue:0.08 alpha:1.0];

    self.fpsLabel = [[UILabel alloc] init];
    self.fpsLabel.text = @"Initializing Vulkan...";
    self.fpsLabel.textColor = [UIColor whiteColor];
    self.fpsLabel.font = [UIFont monospacedSystemFontOfSize:14 weight:UIFontWeightBold];

    UIButton *copyBtn = [UIButton buttonWithType:UIButtonTypeSystem];
    [copyBtn setTitle:@"Copy Log" forState:UIControlStateNormal];
    copyBtn.titleLabel.font = [UIFont boldSystemFontOfSize:15];
    [copyBtn addTarget:self action:@selector(copyLog) forControlEvents:UIControlEventTouchUpInside];

    UIStackView *bar = [[UIStackView alloc] initWithArrangedSubviews:@[self.fpsLabel, copyBtn]];
    bar.axis = UILayoutConstraintAxisHorizontal;
    bar.distribution = UIStackViewDistributionEqualSpacing;
    bar.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:bar];

    self.metalView = [[MetalHostView alloc] init];
    self.metalView.translatesAutoresizingMaskIntoConstraints = NO;
    self.metalView.layer.borderColor = [UIColor colorWithWhite:0.25 alpha:1.0].CGColor;
    self.metalView.layer.borderWidth = 1.0;
    [self.view addSubview:self.metalView];

    self.logView = [[UITextView alloc] init];
    self.logView.editable = NO;
    self.logView.backgroundColor = [UIColor blackColor];
    self.logView.textColor = [UIColor colorWithRed:0.25 green:0.95 blue:0.45 alpha:1.0];
    self.logView.font = [UIFont monospacedSystemFontOfSize:11.5 weight:UIFontWeightRegular];
    self.logView.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:self.logView];

    UILayoutGuide *safe = self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [bar.topAnchor constraintEqualToAnchor:safe.topAnchor constant:6],
        [bar.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:12],
        [bar.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-12],
        [bar.heightAnchor constraintEqualToConstant:34],

        [self.metalView.topAnchor constraintEqualToAnchor:bar.bottomAnchor constant:6],
        [self.metalView.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:8],
        [self.metalView.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-8],
        [self.metalView.heightAnchor constraintEqualToAnchor:safe.heightAnchor multiplier:0.45],

        [self.logView.topAnchor constraintEqualToAnchor:self.metalView.bottomAnchor constant:8],
        [self.logView.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:8],
        [self.logView.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-8],
        [self.logView.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor constant:-8],
    ]];

    [self setupLogRedirect];
}

- (void)viewDidLayoutSubviews {
    [super viewDidLayoutSubviews];
    if (self.started || self.metalView.bounds.size.width <= 0) return;
    self.started = YES;

    CGFloat scale = [UIScreen mainScreen].scale;
    CAMetalLayer *ml = (CAMetalLayer *)self.metalView.layer;
    ml.contentsScale = scale;
    uint32_t w = (uint32_t)(self.metalView.bounds.size.width * scale);
    uint32_t h = (uint32_t)(self.metalView.bounds.size.height * scale);
    ml.drawableSize = CGSizeMake(w, h);

    NSString *dylibPath = [[[NSBundle mainBundle] privateFrameworksPath]
                           stringByAppendingPathComponent:@"libvulkan_kosmickrisp.dylib"];

    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        char *argv_arr[2] = { "vk_smoke_test", (char *)dylibPath.UTF8String };
        vk_smoke_main(2, argv_arr);

        int rc = vk_tri_init(dylibPath.UTF8String, (__bridge void *)ml, w, h);
        dispatch_async(dispatch_get_main_queue(), ^{
            if (rc == 0) {
                self.lastFpsTime = CACurrentMediaTime();
                self.displayLink = [CADisplayLink displayLinkWithTarget:self selector:@selector(onFrame:)];
                [self.displayLink addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
            } else {
                self.fpsLabel.text = @"Graphics Init Failed (see log)";
                self.fpsLabel.textColor = [UIColor systemRedColor];
            }
        });
    });
}

- (void)onFrame:(CADisplayLink *)link {
    self.angle += 0.03f;
    if (vk_tri_draw_frame(self.angle) != 0) {
        [self.displayLink invalidate];
        self.displayLink = nil;
        self.fpsLabel.text = @"Render Error (see log)";
        self.fpsLabel.textColor = [UIColor systemRedColor];
        return;
    }
    self.frameCount++;
    CFTimeInterval now = CACurrentMediaTime();
    if (now - self.lastFpsTime >= 0.5) {
        double fps = self.frameCount / (now - self.lastFpsTime);
        self.fpsLabel.text = [NSString stringWithFormat:@"Vulkan 1.3 (KosmicKrisp) %.1f FPS", fps];
        self.frameCount = 0;
        self.lastFpsTime = now;
    }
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
                [weakSelf.logView scrollRangeToVisible:NSMakeRange(weakSelf.logView.text.length, 0)];
            });
        }
    });
    dispatch_resume(self.readSource);
}

- (void)copyLog {
    [UIPasteboard generalPasteboard].string = self.logView.text ?: @"";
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