// Windows Script Host. Only this process talks to Photoshop COM.
var fs = new ActiveXObject("Scripting.FileSystemObject");
try {
    var code = fs.OpenTextFile(WScript.Arguments(0), 1, false, -1).ReadAll();
    var appPS = new ActiveXObject("Photoshop.Application");
    WScript.Echo(encodeURIComponent(appPS.DoJavaScript(code)));
} catch(e) {
    WScript.Echo(encodeURIComponent("COM ERROR " + e.number + " " + e.message));
    WScript.Quit(2);
}
