import AppKit
import SwiftUI

final class Rail:NSPanel {
    override var canBecomeKey:Bool {true}
    override var canBecomeMain:Bool {false}
}
let id="com.openai.codex"
let defaults=UserDefaults.standard
func bounds(_ pid:pid_t) -> CGRect? {
    guard let windows=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] else {return nil}
    for win in windows where win["kCGWindowOwnerPID"] as? pid_t == pid && win["kCGWindowLayer"] as? Int == 0 {
        guard let d=win["kCGWindowBounds"] as? [String:Any], var f=CGRect(dictionaryRepresentation:d as CFDictionary),
              f.width>=480, f.height>=340 else {continue}
        f.origin.y=(NSScreen.screens.first?.frame.height ?? 0)-f.maxY
        return f
    }
    return nil
}
func locate(_ rect:CGRect, small:Bool, desired:CGFloat)->CGRect {
    let screen=NSScreen.screens.max{ a,b in
        let x=a.frame.intersection(rect), y=b.frame.intersection(rect)
        return x.width*x.height < y.width*y.height
    }?.visibleFrame ?? rect
    let frame=screen.intersection(rect)
    let width:CGFloat=small ? 46 : 308
    let outside=screen.maxX-rect.maxX>=width+12
    let top:CGFloat=small ? 72 : (outside ? 0 : 53)
    let height:CGFloat=small ? 82 : min(desired, max(310,frame.height-top-(outside ? 0 : 92)))
    let right=outside ? rect.maxX+8:frame.maxX-width-8
    let y=max(screen.minY+2,frame.maxY-top-height)
    return CGRect(x:max(screen.minX,right),y:y,width:width,height:height).integral
}
final class App:NSObject,NSApplicationDelegate {
    let model=Model()
    var panel:Rail!
    var item:NSStatusItem!
    var timer:Timer?
    var follow=NSMenuItem(), allSpaces=NSMenuItem(), toggle=NSMenuItem()
    var always=defaults.bool(forKey:"always")
    var tick=0
    var lastPID:pid_t=0
    var running=0
    func applicationDidFinishLaunching(_ note:Notification){
        NSApp.setActivationPolicy(.accessory)
        signal(SIGPIPE, SIG_IGN)
        model.collapsed=CommandLine.arguments.contains("--collapsed")
        let initial=CGRect(x:0,y:0,width:model.collapsed ? 46:308,height:model.collapsed ? 82:770)
        panel=Rail(contentRect:initial,styleMask:[.borderless,.nonactivatingPanel],backing:.buffered,defer:false)
        panel.isOpaque=false; panel.backgroundColor = .clear
        panel.hasShadow=true; panel.hidesOnDeactivate=false
        panel.isFloatingPanel=true; panel.level = .floating
        panel.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.ignoresCycle]
        panel.animationBehavior = .none
        let host=NSHostingView(rootView:Root(model:model))
        host.sizingOptions=[]
        panel.contentView=host
        model.resize={ [weak self] in self?.update() }
        model.refresh={ [weak self] in self?.update() }
        model.onStatus={ [weak self] count in self?.display(count) }
        #if DEBUG
        let args=CommandLine.arguments
        if let i=args.firstIndex(of:"--preview") {
            guard args.count > i+2 else { exit(2) }
            do {
                // Only synthetic fixtures should be supplied for published screenshots.
                let data = try Data(contentsOf: URL(fileURLWithPath:args[i+1]))
                model.stats = try JSONDecoder().decode(Stats.self,from:data)
                model.pin = model.stats.mode == "pin" ? model.stats.id : ""
                model.notes = [:]
                if let j=args.firstIndex(of:"--lang"), args.count>j+1 {
                    model.language = Language(rawValue:args[j+1]) ?? .system
                }
                if args.contains("--expand") { model.expanded=model.stats.agents.first?.id }
                panel.appearance=NSAppearance(named:args.contains("--dark") ? .darkAqua:.aqua)
                panel.contentView?.layoutSubtreeIfNeeded()
                DispatchQueue.main.asyncAfter(deadline:.now()+0.55){
                    host.layoutSubtreeIfNeeded()
                    guard let bitmap=host.bitmapImageRepForCachingDisplay(in:host.bounds) else {exit(3)}
                    host.cacheDisplay(in:host.bounds,to:bitmap)
                    guard let png=bitmap.representation(using:.png,properties:[:]) else {exit(3)}
                    do {
                        try png.write(to:URL(fileURLWithPath:args[i+2]))
                        exit(0)
                    } catch { print(error); exit(3) }
                }
            } catch { print(error); exit(2) }
            return
        }
        #endif
        item=NSStatusBar.system.statusItem(withLength:NSStatusItem.variableLength)
        item.button?.image=NSImage(systemSymbolName:"point.3.connected.trianglepath.dotted",accessibilityDescription:"AgentRail") ?? NSImage(systemSymbolName:"sidebar.right",accessibilityDescription:"AgentRail")
        configureMenu()
        update()
        let t=Timer(timeInterval:0.5,repeats:true){ [weak self] _ in self?.update() }
        t.tolerance=0.06; RunLoop.main.add(t,forMode:.common); timer=t
    }
    func configureMenu() {
        let title = "AgentRail · " + model.t("子 Agent")
        item.button?.toolTip=title
        let menu=NSMenu()
        menu.addItem(withTitle:title,action:nil,keyEquivalent:"")
        menu.addItem(.separator())
        toggle=menu.addItem(withTitle:model.t("收起面板"),action:#selector(fold),keyEquivalent:"")
        follow=menu.addItem(withTitle:model.t("自动跟随 Codex 对话"),action:#selector(autoFollow),keyEquivalent:"")
        allSpaces=menu.addItem(withTitle:model.t("切到其他应用时仍显示"),action:#selector(showAlways),keyEquivalent:"")
        let choice=menu.addItem(withTitle:"Language / 语言",action:nil,keyEquivalent:"")
        let languages=NSMenu()
        for option in Language.allCases {
            let entry=languages.addItem(withTitle:option.label,action:#selector(changeLanguage(_:)),keyEquivalent:"")
            entry.representedObject=option.rawValue
            entry.state=option == model.language ? .on : .off
            entry.target=self
        }
        choice.submenu=languages
        menu.addItem(.separator())
        menu.addItem(withTitle:model.t("退出 AgentRail"),action:#selector(quit),keyEquivalent:"q")
        for it in menu.items where it.action != nil {it.target=self}
        item.menu=menu
    }
    @objc func changeLanguage(_ sender:NSMenuItem) {
        guard let value=sender.representedObject as? String, let option=Language(rawValue:value) else {return}
        model.language=option
        defaults.set(value,forKey:"language")
        configureMenu()
        update()
    }
    @objc func fold(){model.toggle()}
    @objc func autoFollow(){model.choose("")}
    @objc func showAlways(){always.toggle();defaults.set(always,forKey:"always"); update()}
    @objc func quit(){NSApp.terminate(nil)}
    func display(_ n:Int){
        if running != n { running=n; item.button?.title=n>0 ? " \(n)":"" }
    }
    func update(){
        toggle.title=model.t(model.collapsed ? "展开面板":"收起面板")
        follow.state=model.pin.isEmpty ? .on:.off
        allSpaces.state=always ? .on:.off
        let target=NSRunningApplication.runningApplications(withBundleIdentifier:id).first
        if let p=target?.processIdentifier, p != lastPID {
            lastPID=p; model.last = .distantPast
        }
        let visible=always || target?.isActive==true || panel.isKeyWindow && NSWorkspace.shared.frontmostApplication?.bundleIdentifier==Bundle.main.bundleIdentifier
        if visible,let rect=target.flatMap({bounds($0.processIdentifier)}) ?? (always ? NSScreen.main?.visibleFrame:nil) {
            let count=model.stats.agents.count
            let height:CGFloat = model.error || count==0 ? 410 : min(790, CGFloat(287 + 163*min(count,5) + (model.expanded==nil ? 0:144)))
            let frame=locate(rect,small:model.collapsed,desired:height)
            if panel.frame != frame {panel.setFrame(frame,display:true)}
            if !panel.isVisible {panel.orderFrontRegardless()}
        } else if panel.isVisible {panel.orderOut(nil)}
        tick+=1
        if panel.isVisible || tick%8==0 {model.poll(target?.processIdentifier ?? 0)}
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool {
        model.collapsed=false;update();return true
    }
    func applicationWillTerminate(_ notification:Notification){timer?.invalidate();model.reader.queue.async{[model] in model.reader.stop()}}
}
let app=NSApplication.shared
let delegate=App()
app.delegate=delegate
app.run()
