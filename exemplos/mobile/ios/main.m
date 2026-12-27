#include <Python.h>
#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>

static PyObject *startSession(void) {
    NSString *root = NSBundle.mainBundle.resourcePath;
    NSString *home = [root stringByAppendingPathComponent:@"python"];
    NSString *app = [root stringByAppendingPathComponent:@"app"];
    NSString *entry = [NSString stringWithContentsOfFile:[app stringByAppendingPathComponent:@"entry.txt"]
                                               encoding:NSUTF8StringEncoding error:nil];
    NSURL *data = [NSFileManager.defaultManager URLForDirectory:NSApplicationSupportDirectory
                                                      inDomain:NSUserDomainMask appropriateForURL:nil
                                                        create:YES error:nil];
    if (!entry || !data) return NULL;

    PyPreConfig pre;
    PyPreConfig_InitIsolatedConfig(&pre);
    pre.utf8_mode = 1;
    PyStatus status = Py_PreInitialize(&pre);
    if (PyStatus_Exception(status)) return NULL;
    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.write_bytecode = 0;
    config.buffered_stdio = 0;
    config.install_signal_handlers = 1;
    status = PyConfig_SetBytesString(&config, &config.home, home.fileSystemRepresentation);
    if (!PyStatus_Exception(status)) status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) {
        NSLog(@"CPython: %s", status.err_msg ?: "erro de inicialização");
        return NULL;
    }
    PyObject *path = PyUnicode_FromString(app.UTF8String);
    if (!path) return NULL;
    int result = PyList_Append(PySys_GetObject("path"), path);
    Py_DECREF(path);
    if (result < 0) return NULL;
    PyObject *module = PyImport_ImportModule("pymtiger.mobile.ios_ui");
    if (!module) return NULL;
    PyObject *source = PyImport_ImportModule(entry.UTF8String);
    PyObject *session = source ? PyObject_CallMethod(module, "IOSSession", "Os",
                                                     source, data.path.UTF8String) : NULL;
    Py_XDECREF(source);
    Py_DECREF(module);
    return session;
}

@interface Tiger : UIResponder <UIApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate>
@property(strong, nonatomic) UIWindow *window;
@property(strong, nonatomic) WKWebView *web;
@end

@implementation Tiger {
    PyObject *_session;
}

- (void)showPage:(NSString *)form {
    PyObject *page = NULL;
    if (_session) {
        page = form ? PyObject_CallMethod(_session, "page", "s", form.UTF8String)
                    : PyObject_CallMethod(_session, "page", NULL);
    }
    const char *html = page ? PyUnicode_AsUTF8(page) : NULL;
    NSString *document = html ? [NSString stringWithUTF8String:html] :
        @"<meta charset=utf-8><h1>Falha no aplicativo Python. Consulte o console do Xcode.</h1>";
    Py_XDECREF(page);
    if (Py_IsInitialized() && PyErr_Occurred()) PyErr_Print();
    [self.web loadHTMLString:document baseURL:nil];
}

- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    WKWebViewConfiguration *config = [WKWebViewConfiguration new];
    [config.userContentController addScriptMessageHandler:self name:@"tiger"];
    NSString *js = @"document.addEventListener('submit', e => {"
                    "e.preventDefault(); const data = new FormData(e.target);"
                    "if(e.submitter?.name) data.set(e.submitter.name,e.submitter.value);"
                    "window.webkit.messageHandlers.tiger.postMessage(new URLSearchParams(data).toString());"
                    "}, true);";
    [config.userContentController addUserScript:[[WKUserScript alloc] initWithSource:js
        injectionTime:WKUserScriptInjectionTimeAtDocumentStart forMainFrameOnly:YES]];
    self.web = [[WKWebView alloc] initWithFrame:CGRectZero configuration:config];
    self.web.navigationDelegate = self;
    UIViewController *controller = [UIViewController new];
    controller.view = self.web;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = controller;
    [self.window makeKeyAndVisible];
    _session = startSession();
    [self showPage:nil];
    return YES;
}

- (void)webView:(WKWebView *)web decidePolicyForNavigationAction:(WKNavigationAction *)action
    decisionHandler:(void (^)(WKNavigationActionPolicy))decision {
    BOOL local = action.targetFrame.isMainFrame &&
        [action.request.URL.absoluteString isEqualToString:@"about:blank"];
    decision(local ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel);
}

- (void)userContentController:(WKUserContentController *)controller
      didReceiveScriptMessage:(WKScriptMessage *)message {
    if (message.frameInfo.isMainFrame && [message.body isKindOfClass:NSString.class]) {
        [self showPage:message.body];
    }
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass(Tiger.class));
    }
}
