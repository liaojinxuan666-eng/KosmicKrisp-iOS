#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import <CoreGraphics/CoreGraphics.h>
#import <dlfcn.h>
#import <math.h>
#import <stdint.h>
#import <stdlib.h>
#import <string.h>

// ---------------------------------------------------------------------------
// Minimal EGL & GLES 3.2 type/constant definitions (loaded via dlopen/dlsym)
// ---------------------------------------------------------------------------
typedef void *EGLDisplay;
typedef void *EGLConfig;
typedef void *EGLContext;
typedef void *EGLSurface;
typedef unsigned int EGLBoolean;
typedef unsigned int EGLenum;
typedef int32_t EGLint;
typedef intptr_t EGLAttrib;
typedef void *EGLNativeDisplayType;

#define EGL_FALSE                           0
#define EGL_TRUE                            1
#define EGL_NO_DISPLAY                      ((EGLDisplay)0)
#define EGL_NO_CONTEXT                      ((EGLContext)0)
#define EGL_NO_SURFACE                      ((EGLSurface)0)
#define EGL_DEFAULT_DISPLAY                 ((EGLNativeDisplayType)0)
#define EGL_NONE                            0x3038
#define EGL_VENDOR                          0x3053
#define EGL_VERSION                         0x3054
#define EGL_CLIENT_APIS                     0x308D
#define EGL_SURFACE_TYPE                    0x3033
#define EGL_PBUFFER_BIT                     0x0001
#define EGL_RENDERABLE_TYPE                 0x3040
#define EGL_OPENGL_ES2_BIT                  0x0004
#define EGL_OPENGL_BIT                      0x0008
#define EGL_OPENGL_ES3_BIT                  0x0040
#define EGL_RED_SIZE                        0x3024
#define EGL_GREEN_SIZE                      0x3023
#define EGL_BLUE_SIZE                       0x3022
#define EGL_ALPHA_SIZE                      0x3021
#define EGL_OPENGL_ES_API                   0x30A0
#define EGL_OPENGL_API                      0x30A2
#define EGL_CONTEXT_MAJOR_VERSION           0x3098
#define EGL_CONTEXT_MINOR_VERSION           0x30FB
#define EGL_CONTEXT_OPENGL_PROFILE_MASK     0x30FD
#define EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT 0x00000001
#define EGL_PLATFORM_SURFACELESS_MESA       0x31DD

typedef unsigned int GLenum;
typedef unsigned char GLboolean;
typedef unsigned int GLbitfield;
typedef int GLint;
typedef unsigned int GLuint;
typedef int GLsizei;
typedef float GLfloat;
typedef char GLchar;
typedef ptrdiff_t GLsizeiptr;

#define GL_VENDOR                           0x1F00
#define GL_RENDERER                         0x1F01
#define GL_VERSION                          0x1F02
#define GL_SHADING_LANGUAGE_VERSION         0x8B8C
#define GL_COLOR_BUFFER_BIT                 0x00004000
#define GL_TRIANGLES                        0x0004
#define GL_FLOAT                            0x1406
#define GL_UNSIGNED_BYTE                    0x1401
#define GL_RGBA                             0x1908
#define GL_RGBA8                            0x8058
#define GL_TEXTURE_2D                       0x0DE1
#define GL_TEXTURE_MIN_FILTER               0x2801
#define GL_TEXTURE_MAG_FILTER               0x2800
#define GL_LINEAR                           0x2601
#define GL_FRAMEBUFFER                      0x8D40
#define GL_COLOR_ATTACHMENT0                0x8CE0
#define GL_FRAMEBUFFER_COMPLETE             0x8CD5
#define GL_VERTEX_SHADER                    0x8B31
#define GL_FRAGMENT_SHADER                  0x8B30
#define GL_COMPILE_STATUS                   0x8B81
#define GL_LINK_STATUS                      0x8B82
#define GL_ARRAY_BUFFER                     0x8892
#define GL_STATIC_DRAW                      0x88E4

// EGL function pointers
typedef EGLDisplay (*PFN_eglGetPlatformDisplay)(EGLenum, void *, const EGLAttrib *);
typedef EGLDisplay (*PFN_eglGetDisplay)(EGLNativeDisplayType);
typedef EGLBoolean (*PFN_eglInitialize)(EGLDisplay, EGLint *, EGLint *);
typedef const char *(*PFN_eglQueryString)(EGLDisplay, EGLint);
typedef EGLBoolean (*PFN_eglBindAPI)(EGLenum);
typedef EGLBoolean (*PFN_eglChooseConfig)(EGLDisplay, const EGLint *, EGLConfig *, EGLint, EGLint *);
typedef EGLContext (*PFN_eglCreateContext)(EGLDisplay, EGLConfig, EGLContext, const EGLint *);
typedef EGLBoolean (*PFN_eglMakeCurrent)(EGLDisplay, EGLSurface, EGLSurface, EGLContext);
typedef EGLBoolean (*PFN_eglDestroyContext)(EGLDisplay, EGLContext);
typedef EGLint (*PFN_eglGetError)(void);

// GLES3 function pointers
typedef const unsigned char *(*PFN_glGetString)(GLenum);
typedef GLenum (*PFN_glGetError)(void);
typedef void (*PFN_glGenFramebuffers)(GLsizei, GLuint *);
typedef void (*PFN_glBindFramebuffer)(GLenum, GLuint);
typedef void (*PFN_glGenTextures)(GLsizei, GLuint *);
typedef void (*PFN_glBindTexture)(GLenum, GLuint);
typedef void (*PFN_glTexImage2D)(GLenum, GLint, GLint, GLsizei, GLsizei, GLint, GLenum, GLenum, const void *);
typedef void (*PFN_glTexParameteri)(GLenum, GLenum, GLint);
typedef void (*PFN_glFramebufferTexture2D)(GLenum, GLenum, GLenum, GLuint, GLint);
typedef GLenum (*PFN_glCheckFramebufferStatus)(GLenum);
typedef void (*PFN_glViewport)(GLint, GLint, GLsizei, GLsizei);
typedef void (*PFN_glClearColor)(GLfloat, GLfloat, GLfloat, GLfloat);
typedef void (*PFN_glClear)(GLbitfield);
typedef GLuint (*PFN_glCreateShader)(GLenum);
typedef void (*PFN_glShaderSource)(GLuint, GLsizei, const GLchar *const *, const GLint *);
typedef void (*PFN_glCompileShader)(GLuint);
typedef void (*PFN_glGetShaderiv)(GLuint, GLenum, GLint *);
typedef void (*PFN_glGetShaderInfoLog)(GLuint, GLsizei, GLsizei *, GLchar *);
typedef GLuint (*PFN_glCreateProgram)(void);
typedef void (*PFN_glAttachShader)(GLuint, GLuint);
typedef void (*PFN_glLinkProgram)(GLuint);
typedef void (*PFN_glGetProgramiv)(GLuint, GLenum, GLint *);
typedef void (*PFN_glGetProgramInfoLog)(GLuint, GLsizei, GLsizei *, GLchar *);
typedef void (*PFN_glUseProgram)(GLuint);
typedef GLint (*PFN_glGetUniformLocation)(GLuint, const GLchar *);
typedef void (*PFN_glUniform1f)(GLint, GLfloat);
typedef void (*PFN_glGenVertexArrays)(GLsizei, GLuint *);
typedef void (*PFN_glBindVertexArray)(GLuint);
typedef void (*PFN_glGenBuffers)(GLsizei, GLuint *);
typedef void (*PFN_glBindBuffer)(GLenum, GLuint);
typedef void (*PFN_glBufferData)(GLenum, GLsizeiptr, const void *, GLenum);
typedef void (*PFN_glEnableVertexAttribArray)(GLuint);
typedef void (*PFN_glVertexAttribPointer)(GLuint, GLint, GLenum, GLboolean, GLsizei, const void *);
typedef void (*PFN_glDrawArrays)(GLenum, GLint, GLsizei);
typedef void (*PFN_glFinish)(void);
typedef void (*PFN_glReadPixels)(GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, void *);

static const int kFBOSize = 512;

@interface ZinkTestViewController : UIViewController {
    void *_vkLib;
    void *_galliumLib;
    void *_eglLib;
    void *_glesLib;

    PFN_eglGetPlatformDisplay _eglGetPlatformDisplay;
    PFN_eglGetDisplay _eglGetDisplay;
    PFN_eglInitialize _eglInitialize;
    PFN_eglQueryString _eglQueryString;
    PFN_eglBindAPI _eglBindAPI;
    PFN_eglChooseConfig _eglChooseConfig;
    PFN_eglCreateContext _eglCreateContext;
    PFN_eglMakeCurrent _eglMakeCurrent;
    PFN_eglDestroyContext _eglDestroyContext;
    PFN_eglGetError _eglGetError;

    PFN_glGetString _glGetString;
    PFN_glGetError _glGetError;
    PFN_glGenFramebuffers _glGenFramebuffers;
    PFN_glBindFramebuffer _glBindFramebuffer;
    PFN_glGenTextures _glGenTextures;
    PFN_glBindTexture _glBindTexture;
    PFN_glTexImage2D _glTexImage2D;
    PFN_glTexParameteri _glTexParameteri;
    PFN_glFramebufferTexture2D _glFramebufferTexture2D;
    PFN_glCheckFramebufferStatus _glCheckFramebufferStatus;
    PFN_glViewport _glViewport;
    PFN_glClearColor _glClearColor;
    PFN_glClear _glClear;
    PFN_glCreateShader _glCreateShader;
    PFN_glShaderSource _glShaderSource;
    PFN_glCompileShader _glCompileShader;
    PFN_glGetShaderiv _glGetShaderiv;
    PFN_glGetShaderInfoLog _glGetShaderInfoLog;
    PFN_glCreateProgram _glCreateProgram;
    PFN_glAttachShader _glAttachShader;
    PFN_glLinkProgram _glLinkProgram;
    PFN_glGetProgramiv _glGetProgramiv;
    PFN_glGetProgramInfoLog _glGetProgramInfoLog;
    PFN_glUseProgram _glUseProgram;
    PFN_glGetUniformLocation _glGetUniformLocation;
    PFN_glUniform1f _glUniform1f;
    PFN_glGenVertexArrays _glGenVertexArrays;
    PFN_glBindVertexArray _glBindVertexArray;
    PFN_glGenBuffers _glGenBuffers;
    PFN_glBindBuffer _glBindBuffer;
    PFN_glBufferData _glBufferData;
    PFN_glEnableVertexAttribArray _glEnableVertexAttribArray;
    PFN_glVertexAttribPointer _glVertexAttribPointer;
    PFN_glDrawArrays _glDrawArrays;
    PFN_glFinish _glFinish;
    PFN_glReadPixels _glReadPixels;

    EGLDisplay _dpy;
    EGLContext _ctx;
    GLuint _fbo;
    GLuint _tex;
    GLuint _prog;
    GLuint _vao;
    GLuint _vbo;
    GLint _uAngleLoc;

    uint8_t *_pixelBuf;
    float _angle;
    CFTimeInterval _fpsLastTime;
    int _fpsFrames;
    BOOL _renderReady;
}
@property (nonatomic, strong) UILabel *statusLabel;
@property (nonatomic, strong) UIButton *logCopyButton;
@property (nonatomic, strong) UIImageView *previewView;
@property (nonatomic, strong) UITextView *logView;
@property (nonatomic, strong) NSMutableString *logBuffer;
@property (nonatomic, strong) CADisplayLink *displayLink;
@end

@implementation ZinkTestViewController

- (void)logLine:(NSString *)fmt, ... {
    va_list args;
    va_start(args, fmt);
    NSString *line = [[NSString alloc] initWithFormat:fmt arguments:args];
    va_end(args);
    NSLog(@"[KK+Zink] %@", line);
    [self.logBuffer appendFormat:@"%@\n", line];
    self.logView.text = self.logBuffer;
    if (self.logView.text.length > 0) {
        [self.logView scrollRangeToVisible:NSMakeRange(self.logView.text.length - 1, 1)];
    }
}

- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = [UIColor colorWithRed:0.06 green:0.07 blue:0.10 alpha:1.0];
    self.logBuffer = [NSMutableString string];
    _pixelBuf = (uint8_t *)calloc((size_t)kFBOSize * kFBOSize * 4, 1);

    // Top bar
    self.statusLabel = [[UILabel alloc] init];
    self.statusLabel.text = @"KosmicKrisp + Zink (iOS)";
    self.statusLabel.textColor = [UIColor whiteColor];
    self.statusLabel.font = [UIFont monospacedSystemFontOfSize:14 weight:UIFontWeightBold];
    self.statusLabel.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:self.statusLabel];

    UIButtonConfiguration *btnCfg = [UIButtonConfiguration filledButtonConfiguration];
    btnCfg.title = @"Copy Log";
    btnCfg.baseBackgroundColor = [UIColor colorWithRed:0.16 green:0.42 blue:0.86 alpha:1.0];
    btnCfg.baseForegroundColor = [UIColor whiteColor];
    btnCfg.contentInsets = NSDirectionalEdgeInsetsMake(6, 12, 6, 12);
    btnCfg.cornerStyle = UIButtonConfigurationCornerStyleMedium;
    self.logCopyButton = [UIButton buttonWithConfiguration:btnCfg primaryAction:nil];
    self.logCopyButton.translatesAutoresizingMaskIntoConstraints = NO;
    [self.logCopyButton addTarget:self action:@selector(onCopyLog) forControlEvents:UIControlEventTouchUpInside];
    [self.view addSubview:self.logCopyButton];

    // Rendered FBO preview
    self.previewView = [[UIImageView alloc] init];
    self.previewView.backgroundColor = [UIColor colorWithRed:0.08 green:0.11 blue:0.19 alpha:1.0];
    self.previewView.contentMode = UIViewContentModeScaleAspectFit;
    self.previewView.layer.cornerRadius = 10;
    self.previewView.layer.borderWidth = 1;
    self.previewView.layer.borderColor = [UIColor colorWithWhite:0.25 alpha:1.0].CGColor;
    self.previewView.clipsToBounds = YES;
    self.previewView.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:self.previewView];

    // Monospace diagnostic log
    self.logView = [[UITextView alloc] init];
    self.logView.backgroundColor = [UIColor colorWithRed:0.04 green:0.05 blue:0.07 alpha:1.0];
    self.logView.textColor = [UIColor colorWithRed:0.86 green:0.93 blue:0.88 alpha:1.0];
    self.logView.font = [UIFont monospacedSystemFontOfSize:11.5 weight:UIFontWeightRegular];
    self.logView.editable = NO;
    self.logView.layer.cornerRadius = 10;
    self.logView.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:self.logView];

    UILayoutGuide *safe = self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [self.statusLabel.topAnchor constraintEqualToAnchor:safe.topAnchor constant:8],
        [self.statusLabel.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:14],
        [self.statusLabel.trailingAnchor constraintLessThanOrEqualToAnchor:self.logCopyButton.leadingAnchor constant:-8],

        [self.logCopyButton.centerYAnchor constraintEqualToAnchor:self.statusLabel.centerYAnchor],
        [self.logCopyButton.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-14],

        [self.previewView.topAnchor constraintEqualToAnchor:self.logCopyButton.bottomAnchor constant:10],
        [self.previewView.centerXAnchor constraintEqualToAnchor:safe.centerXAnchor],
        [self.previewView.widthAnchor constraintEqualToAnchor:safe.widthAnchor multiplier:0.72],
        [self.previewView.heightAnchor constraintEqualToAnchor:self.previewView.widthAnchor],

        [self.logView.topAnchor constraintEqualToAnchor:self.previewView.bottomAnchor constant:10],
        [self.logView.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:12],
        [self.logView.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-12],
        [self.logView.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor constant:-10],
    ]];

    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(0.25 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
        [self runFullTestSuite];
    });
}

- (void)onCopyLog {
    [UIPasteboard generalPasteboard].string = self.logBuffer;
    UIButtonConfiguration *cfg = self.logCopyButton.configuration;
    cfg.title = @"Copied!";
    self.logCopyButton.configuration = cfg;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(1.2 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
        UIButtonConfiguration *c = self.logCopyButton.configuration;
        c.title = @"Copy Log";
        self.logCopyButton.configuration = c;
    });
}

- (void *)loadDylib:(NSString *)name {
    NSString *rpath = [NSString stringWithFormat:@"@rpath/%@", name];
    void *h = dlopen(rpath.UTF8String, RTLD_NOW | RTLD_GLOBAL);
    if (!h) {
        NSString *fwPath = [[NSBundle mainBundle].privateFrameworksPath stringByAppendingPathComponent:name];
        h = dlopen(fwPath.UTF8String, RTLD_NOW | RTLD_GLOBAL);
    }
    if (!h) {
        [self logLine:@"[FAIL] dlopen(%@): %s", name, dlerror() ?: "unknown"];
    } else {
        [self logLine:@"[PASS] dlopen(%@) = %p", name, h];
    }
    return h;
}

- (BOOL)loadSymbols {
    #define LOAD_EGL(fn) do { \
        _##fn = (PFN_##fn)dlsym(_eglLib, #fn); \
        if (!_##fn) { [self logLine:@"[FAIL] dlsym(%s) missing", #fn]; return NO; } \
    } while (0)
    #define LOAD_GL(fn) do { \
        _##fn = (PFN_##fn)dlsym(_glesLib, #fn); \
        if (!_##fn) { [self logLine:@"[FAIL] dlsym(%s) missing", #fn]; return NO; } \
    } while (0)

    _eglGetPlatformDisplay = (PFN_eglGetPlatformDisplay)dlsym(_eglLib, "eglGetPlatformDisplay");
    LOAD_EGL(eglGetDisplay);
    LOAD_EGL(eglInitialize);
    LOAD_EGL(eglQueryString);
    LOAD_EGL(eglBindAPI);
    LOAD_EGL(eglChooseConfig);
    LOAD_EGL(eglCreateContext);
    LOAD_EGL(eglMakeCurrent);
    LOAD_EGL(eglDestroyContext);
    LOAD_EGL(eglGetError);

    LOAD_GL(glGetString);
    LOAD_GL(glGetError);
    LOAD_GL(glGenFramebuffers);
    LOAD_GL(glBindFramebuffer);
    LOAD_GL(glGenTextures);
    LOAD_GL(glBindTexture);
    LOAD_GL(glTexImage2D);
    LOAD_GL(glTexParameteri);
    LOAD_GL(glFramebufferTexture2D);
    LOAD_GL(glCheckFramebufferStatus);
    LOAD_GL(glViewport);
    LOAD_GL(glClearColor);
    LOAD_GL(glClear);
    LOAD_GL(glCreateShader);
    LOAD_GL(glShaderSource);
    LOAD_GL(glCompileShader);
    LOAD_GL(glGetShaderiv);
    LOAD_GL(glGetShaderInfoLog);
    LOAD_GL(glCreateProgram);
    LOAD_GL(glAttachShader);
    LOAD_GL(glLinkProgram);
    LOAD_GL(glGetProgramiv);
    LOAD_GL(glGetProgramInfoLog);
    LOAD_GL(glUseProgram);
    LOAD_GL(glGetUniformLocation);
    LOAD_GL(glUniform1f);
    LOAD_GL(glGenVertexArrays);
    LOAD_GL(glBindVertexArray);
    LOAD_GL(glGenBuffers);
    LOAD_GL(glBindBuffer);
    LOAD_GL(glBufferData);
    LOAD_GL(glEnableVertexAttribArray);
    LOAD_GL(glVertexAttribPointer);
    LOAD_GL(glDrawArrays);
    LOAD_GL(glFinish);
    LOAD_GL(glReadPixels);
    #undef LOAD_EGL
    #undef LOAD_GL
    return YES;
}

- (GLuint)compileShader:(GLenum)type source:(const char *)src {
    GLuint sh = _glCreateShader(type);
    _glShaderSource(sh, 1, &src, NULL);
    _glCompileShader(sh);
    GLint ok = 0;
    _glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char buf[512] = {0};
        _glGetShaderInfoLog(sh, sizeof(buf) - 1, NULL, buf);
        [self logLine:@"[FAIL] Shader compile error: %s", buf];
        return 0;
    }
    return sh;
}

- (void)probeDesktopOpenGL {
    [self logLine:@"\n--- Test 3: Desktop OpenGL 4.x Probe ---"];
    if (!_eglBindAPI(EGL_OPENGL_API)) {
        [self logLine:@"[INFO] eglBindAPI(EGL_OPENGL_API) not supported (err=0x%x)", _eglGetError()];
        return;
    }
    const EGLint cfgAttr[] = {
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };
    EGLConfig cfg = NULL;
    EGLint num = 0;
    if (!_eglChooseConfig(_dpy, cfgAttr, &cfg, 1, &num) || num == 0) {
        [self logLine:@"[INFO] No Desktop OpenGL EGLConfig (err=0x%x)", _eglGetError()];
        return;
    }
    const EGLint ctxAttr[] = {
        EGL_CONTEXT_MAJOR_VERSION, 4,
        EGL_CONTEXT_MINOR_VERSION, 1,
        EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT,
        EGL_NONE
    };
    EGLContext glCtx = _eglCreateContext(_dpy, cfg, EGL_NO_CONTEXT, ctxAttr);
    if (glCtx == EGL_NO_CONTEXT) {
        const EGLint fallbackAttr[] = { EGL_NONE };
        glCtx = _eglCreateContext(_dpy, cfg, EGL_NO_CONTEXT, fallbackAttr);
    }
    if (glCtx != EGL_NO_CONTEXT && _eglMakeCurrent(_dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, glCtx)) {
        [self logLine:@"[PASS] Desktop GL_VENDOR  : %s", (const char *)_glGetString(GL_VENDOR) ?: "(null)"];
        [self logLine:@"[PASS] Desktop GL_RENDERER: %s", (const char *)_glGetString(GL_RENDERER) ?: "(null)"];
        [self logLine:@"[PASS] Desktop GL_VERSION : %s", (const char *)_glGetString(GL_VERSION) ?: "(null)"];
        _eglMakeCurrent(_dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        _eglDestroyContext(_dpy, glCtx);
    } else {
        [self logLine:@"[INFO] Desktop GL context unavailable (err=0x%x)", _eglGetError()];
    }
}

- (void)runFullTestSuite {
    [self logLine:@"=== KosmicKrisp + Zink iOS Test ==="];
    [self logLine:@"iOS: %@", [UIDevice currentDevice].systemVersion];

    // Configure Mesa / Zink environment before loading EGL
    NSString *driDir = [[NSBundle mainBundle].privateFrameworksPath stringByAppendingPathComponent:@"dri"];
    setenv("EGL_PLATFORM", "surfaceless", 1);
    setenv("GALLIUM_DRIVER", "zink", 1);
    setenv("MESA_LOADER_DRIVER_OVERRIDE", "zink", 1);
    setenv("LIBGL_DRIVERS_PATH", driDir.UTF8String, 1);
    setenv("EGL_LOG_LEVEL", "info", 1);
    [self logLine:@"LIBGL_DRIVERS_PATH = %@", driDir];

    // Test 1: Load dylibs
    [self logLine:@"\n--- Test 1: Dynamic Library Loading ---"];
    _vkLib      = [self loadDylib:@"libvulkan_kosmickrisp.dylib"];
    _galliumLib = [self loadDylib:@"libgallium-26.1.8.dylib"];
    _eglLib     = [self loadDylib:@"libEGL.1.dylib"];
    _glesLib    = [self loadDylib:@"libGLESv2.2.dylib"];
    if (!_vkLib || !_galliumLib || !_eglLib || !_glesLib) {
        self.statusLabel.text = @"FAIL: dylib load";
        return;
    }
    void *vkGetProc = dlsym(_vkLib, "vkGetInstanceProcAddr");
    [self logLine:@"[%@] vkGetInstanceProcAddr = %p", vkGetProc ? @"PASS" : @"FAIL", vkGetProc];
    if (![self loadSymbols]) {
        self.statusLabel.text = @"FAIL: dlsym";
        return;
    }

    // Test 2: EGL Surfaceless Init
    [self logLine:@"\n--- Test 2: EGL + Zink Init ---"];
    if (_eglGetPlatformDisplay) {
        _dpy = _eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
    }
    if (_dpy == EGL_NO_DISPLAY) {
        _dpy = _eglGetDisplay(EGL_DEFAULT_DISPLAY);
    }
    if (_dpy == EGL_NO_DISPLAY) {
        [self logLine:@"[FAIL] eglGetDisplay returned EGL_NO_DISPLAY (err=0x%x)", _eglGetError()];
        self.statusLabel.text = @"FAIL: EGL display";
        return;
    }
    EGLint major = 0, minor = 0;
    if (!_eglInitialize(_dpy, &major, &minor)) {
        [self logLine:@"[FAIL] eglInitialize failed (err=0x%x)", _eglGetError()];
        self.statusLabel.text = @"FAIL: eglInitialize";
        return;
    }
    [self logLine:@"[PASS] EGL %d.%d initialized", major, minor];
    [self logLine:@"EGL_VENDOR     : %s", _eglQueryString(_dpy, EGL_VENDOR) ?: "(null)"];
    [self logLine:@"EGL_VERSION    : %s", _eglQueryString(_dpy, EGL_VERSION) ?: "(null)"];
    [self logLine:@"EGL_CLIENT_APIS: %s", _eglQueryString(_dpy, EGL_CLIENT_APIS) ?: "(null)"];

    // Test 3: Optional Desktop OpenGL 4.x probe
    [self probeDesktopOpenGL];

    // Test 4: OpenGL ES 3.2 Context
    [self logLine:@"\n--- Test 4: OpenGL ES 3.2 Context ---"];
    if (!_eglBindAPI(EGL_OPENGL_ES_API)) {
        [self logLine:@"[FAIL] eglBindAPI(EGL_OPENGL_ES_API) err=0x%x", _eglGetError()];
        return;
    }
    const EGLint esCfgAttr[] = {
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };
    EGLConfig cfg = NULL;
    EGLint numCfg = 0;
    if (!_eglChooseConfig(_dpy, esCfgAttr, &cfg, 1, &numCfg) || numCfg == 0) {
        const EGLint fallbackCfg[] = {
            EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
            EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
            EGL_NONE
        };
        if (!_eglChooseConfig(_dpy, fallbackCfg, &cfg, 1, &numCfg) || numCfg == 0) {
            [self logLine:@"[FAIL] eglChooseConfig failed (err=0x%x)", _eglGetError()];
            self.statusLabel.text = @"FAIL: EGLConfig";
            return;
        }
    }
    const EGLint ctxAttr[] = {
        EGL_CONTEXT_MAJOR_VERSION, 3,
        EGL_CONTEXT_MINOR_VERSION, 0,
        EGL_NONE
    };
    _ctx = _eglCreateContext(_dpy, cfg, EGL_NO_CONTEXT, ctxAttr);
    if (_ctx == EGL_NO_CONTEXT) {
        [self logLine:@"[FAIL] eglCreateContext(GLES3) err=0x%x", _eglGetError()];
        self.statusLabel.text = @"FAIL: GLES3 ctx";
        return;
    }
    if (!_eglMakeCurrent(_dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, _ctx)) {
        [self logLine:@"[FAIL] eglMakeCurrent err=0x%x", _eglGetError()];
        self.statusLabel.text = @"FAIL: MakeCurrent";
        return;
    }

    [self logLine:@"[PASS] GL_VENDOR  : %s", (const char *)_glGetString(GL_VENDOR) ?: "(null)"];
    [self logLine:@"[PASS] GL_RENDERER: %s", (const char *)_glGetString(GL_RENDERER) ?: "(null)"];
    [self logLine:@"[PASS] GL_VERSION : %s", (const char *)_glGetString(GL_VERSION) ?: "(null)"];
    [self logLine:@"[PASS] GLSL       : %s", (const char *)_glGetString(GL_SHADING_LANGUAGE_VERSION) ?: "(null)"];

    // Test 5: Offscreen FBO + GLSL ES 3.00 Render + glReadPixels
    [self logLine:@"\n--- Test 5: FBO Render & Readback ---"];
    _glGenTextures(1, &_tex);
    _glBindTexture(GL_TEXTURE_2D, _tex);
    _glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, kFBOSize, kFBOSize, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    _glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    _glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);

    _glGenFramebuffers(1, &_fbo);
    _glBindFramebuffer(GL_FRAMEBUFFER, _fbo);
    _glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, _tex, 0);
    GLenum fbStatus = _glCheckFramebufferStatus(GL_FRAMEBUFFER);
    if (fbStatus != GL_FRAMEBUFFER_COMPLETE) {
        [self logLine:@"[FAIL] FBO incomplete: 0x%x", fbStatus];
        self.statusLabel.text = @"FAIL: FBO";
        return;
    }
    [self logLine:@"[PASS] FBO %dx%d RGBA8 complete", kFBOSize, kFBOSize];

    const char *vsSrc =
        "#version 300 es\n"
        "layout(location = 0) in vec2 aPos;\n"
        "layout(location = 1) in vec3 aCol;\n"
        "uniform float uAngle;\n"
        "out vec3 vCol;\n"
        "void main() {\n"
        "    float c = cos(uAngle), s = sin(uAngle);\n"
        "    vec2 p = vec2(aPos.x * c - aPos.y * s, aPos.x * s + aPos.y * c);\n"
        "    gl_Position = vec4(p.x, -p.y, 0.0, 1.0);\n"
        "    vCol = aCol;\n"
        "}\n";

    const char *fsSrc =
        "#version 300 es\n"
        "precision highp float;\n"
        "in vec3 vCol;\n"
        "out vec4 FragColor;\n"
        "void main() {\n"
        "    FragColor = vec4(vCol, 1.0);\n"
        "}\n";

    GLuint vs = [self compileShader:GL_VERTEX_SHADER source:vsSrc];
    GLuint fs = [self compileShader:GL_FRAGMENT_SHADER source:fsSrc];
    if (!vs || !fs) {
        self.statusLabel.text = @"FAIL: Shader";
        return;
    }
    _prog = _glCreateProgram();
    _glAttachShader(_prog, vs);
    _glAttachShader(_prog, fs);
    _glLinkProgram(_prog);
    GLint linked = 0;
    _glGetProgramiv(_prog, GL_LINK_STATUS, &linked);
    if (!linked) {
        char buf[512] = {0};
        _glGetProgramInfoLog(_prog, sizeof(buf) - 1, NULL, buf);
        [self logLine:@"[FAIL] Program link error: %s", buf];
        return;
    }
    _uAngleLoc = _glGetUniformLocation(_prog, "uAngle");
    [self logLine:@"[PASS] GLSL ES 3.00 pipeline linked (uAngle=%d)", _uAngleLoc];

    static const float verts[] = {
        // x,     y,     r,    g,    b
         0.00f,  0.72f, 1.0f, 0.2f, 0.2f,
        -0.68f, -0.52f, 0.2f, 1.0f, 0.3f,
         0.68f, -0.52f, 0.2f, 0.5f, 1.0f,
    };
    _glGenVertexArrays(1, &_vao);
    _glBindVertexArray(_vao);
    _glGenBuffers(1, &_vbo);
    _glBindBuffer(GL_ARRAY_BUFFER, _vbo);
    _glBufferData(GL_ARRAY_BUFFER, sizeof(verts), verts, GL_STATIC_DRAW);
    _glEnableVertexAttribArray(0);
    _glVertexAttribPointer(0, 2, GL_FLOAT, 0, 5 * sizeof(float), (void *)0);
    _glEnableVertexAttribArray(1);
    _glVertexAttribPointer(1, 3, GL_FLOAT, 0, 5 * sizeof(float), (void *)(2 * sizeof(float)));

    // Render frame 0 & verify pixels
    [self renderAndBlitFrame:0.0f];

    uint8_t *bg = _pixelBuf + (4 * kFBOSize + 4) * 4;
    uint8_t *ctr = _pixelBuf + ((kFBOSize / 2) * kFBOSize + (kFBOSize / 2)) * 4;
    [self logLine:@"Pixel(4,4)     = RGBA(%u, %u, %u, %u)", bg[0], bg[1], bg[2], bg[3]];
    [self logLine:@"Pixel(256,256) = RGBA(%u, %u, %u, %u)", ctr[0], ctr[1], ctr[2], ctr[3]];

    BOOL bgOK = (abs((int)bg[0] - 20) <= 4 && abs((int)bg[1] - 28) <= 4 && abs((int)bg[2] - 51) <= 4);
    BOOL triOK = ((int)ctr[0] + (int)ctr[1] + (int)ctr[2] > 200);
    [self logLine:@"[%@] GPU Readback Check (bg=%@, tri=%@)",
        (bgOK && triOK) ? @"PASS" : @"FAIL",
        bgOK ? @"OK" : @"BAD",
        triOK ? @"OK" : @"BAD"];

    if (bgOK && triOK) {
        [self logLine:@"\n=== ALL TESTS PASSED! Starting live loop ==="];
        _renderReady = YES;
        _fpsLastTime = CACurrentMediaTime();
        self.displayLink = [CADisplayLink displayLinkWithTarget:self selector:@selector(onTick:)];
        [self.displayLink addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
    } else {
        self.statusLabel.text = @"FAIL: Readback";
    }
}

- (void)renderAndBlitFrame:(float)angle {
    _glBindFramebuffer(GL_FRAMEBUFFER, _fbo);
    _glViewport(0, 0, kFBOSize, kFBOSize);
    _glClearColor(0.08f, 0.11f, 0.20f, 1.0f);
    _glClear(GL_COLOR_BUFFER_BIT);
    _glUseProgram(_prog);
    _glUniform1f(_uAngleLoc, angle);
    _glBindVertexArray(_vao);
    _glDrawArrays(GL_TRIANGLES, 0, 3);
    _glFinish();
    _glReadPixels(0, 0, kFBOSize, kFBOSize, GL_RGBA, GL_UNSIGNED_BYTE, _pixelBuf);

    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGDataProviderRef prov = CGDataProviderCreateWithData(NULL, _pixelBuf, (size_t)kFBOSize * kFBOSize * 4, NULL);
    CGImageRef cgImg = CGImageCreate(
        kFBOSize, kFBOSize, 8, 32, kFBOSize * 4, cs,
        kCGBitmapByteOrderDefault | kCGImageAlphaNoneSkipLast,
        prov, NULL, false, kCGRenderingIntentDefault
    );
    if (cgImg) {
        self.previewView.image = [UIImage imageWithCGImage:cgImg];
        CGImageRelease(cgImg);
    }
    CGDataProviderRelease(prov);
    CGColorSpaceRelease(cs);
}

- (void)onTick:(CADisplayLink *)link {
    if (!_renderReady) return;
    _angle += 0.03f;
    [self renderAndBlitFrame:_angle];

    _fpsFrames++;
    CFTimeInterval now = CACurrentMediaTime();
    if (now - _fpsLastTime >= 0.5) {
        double fps = _fpsFrames / (now - _fpsLastTime);
        self.statusLabel.text = [NSString stringWithFormat:@"Zink+KK PASS | %.1f FPS", fps];
        _fpsFrames = 0;
        _fpsLastTime = now;
    }
}

- (void)dealloc {
    [self.displayLink invalidate];
    free(_pixelBuf);
}

@end

@interface AppDelegate : UIResponder <UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation AppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    self.window = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.rootViewController = [[ZinkTestViewController alloc] init];
    [self.window makeKeyAndVisible];
    return YES;
}
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([AppDelegate class]));
    }
}