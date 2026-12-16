#if canImport(AppKit)
import AppKit
import Foundation

final class OwnedFixture: NSObject {
    private let main=NSButton(title:"Activate",target:nil,action:nil)
    private let decoy=NSButton(title:"Activate",target:nil,action:nil)
    private var effect=0
    private var wrong=0
    override init() {
        super.init()
        main.target=self;main.action=#selector(onMain(_:))
        decoy.target=self;decoy.action=#selector(onDecoy(_:))
    }
    @objc private func onMain(_ sender:NSButton) {
        if sender===main {effect+=1}
        else {wrong+=1}
    }
    @objc private func onDecoy(_ sender:NSButton) {wrong+=1}
    func run(_ mode:String)->[String:Any]{
        let allowed=(mode=="once")
        if allowed{main.performClick(nil)}
        return ["fixture":true,"mode":mode,"observed_count":effect,"decoy_count":wrong,
                "verified":wrong==0 && effect==(allowed ? 1:0)]
    }
}
let app=NSApplication.shared
_ = app.setActivationPolicy(.prohibited)
guard app.activationPolicy() == .prohibited else{exit(3)}
let start=NSWorkspace.shared.frontmostApplication?.processIdentifier
let mode=CommandLine.arguments.dropFirst().first ?? "stop"
guard mode=="once" || mode=="stop" else{exit(2)}
var result=OwnedFixture().run(mode)
result["no_visible_window"] = app.windows.allSatisfy{ !$0.isVisible }
result["foreground_unchanged_at_return"] = NSWorkspace.shared.frontmostApplication?.processIdentifier==start
let bytes=try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys])
print(String(decoding:bytes,as:UTF8.self))
#else
import Foundation
print("{\"result\":\"unsupported_platform\"}")
#endif
