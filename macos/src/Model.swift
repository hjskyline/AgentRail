import Foundation
import AppKit
import SwiftUI

struct ContextWindow: Decodable, Equatable {
    let used, limit: Int
    var valid: Bool { used >= 0 && limit > 0 }
    var remaining: Int { valid ? max(0, limit - used) : 0 }
    var fraction: Double { valid ? min(1, Double(used) / Double(limit)) : 0 }
    var percentLeft: String {
        guard valid else { return "—" }
        let value = Double(remaining) * 100 / Double(limit)
        if remaining > 0 && value < 1 { return "<1%" }
        if used > 0 && value > 99 { return ">99%" }
        return "\(Int(value.rounded()))%"
    }
}

struct Agent: Identifiable, Decodable, Equatable {
    let id, name, task, path, status, activity: String
    let depth: Int
    let started, elapsed: Double
    let ended: Double?
    let tokens: Int?
    let context: ContextWindow?
    var active: Bool { status == "running" || status == "waiting" }
    var label: String {
        ["running":"运行中","waiting":"等待中","done":"已完成","stopped":"已停止","failed":"失败"][status] ?? "未知"
    }
    var tone: Color {
        switch status {
        case "running": return .blue
        case "done": return Color(nsColor:NSColor(name:nil) { $0.bestMatch(from:[.darkAqua,.aqua]) == .darkAqua ? .systemMint : NSColor(srgbRed:0.00,green:0.46,blue:0.39,alpha:1) })
        case "failed": return .red
        case "waiting": return .orange
        default: return .secondary
        }
    }
}

struct Choice: Decodable, Identifiable, Equatable {
    let id, title: String
}
struct Stats: Decodable, Equatable {
    let id, title, mode: String
    let agents: [Agent]
    let choices: [Choice]
    let context: ContextWindow?
    var count: Int { agents.filter(\.active).count }
    var usage: Int? {
        let n = agents.compactMap(\.tokens)
        return n.isEmpty && !agents.isEmpty ? nil : n.reduce(0,+)
    }
    static let empty = Stats(id:"",title:"正在连接 Codex…", mode:"live", agents:[],choices:[],context:nil)
}

func compact(_ value: Int?) -> String {
    guard let n = value else { return "—" }
    for (size, unit) in [(1000000000,"B"),(1000000,"M"),(1000,"K")] where n >= size {
        return String(format:n >= size*100 ? "%.0f%@" : "%.2f%@",Double(n)/Double(size),unit)
    }
    return String(n)
}
func clock(_ seconds: Double) -> String {
    let n = max(0,Int(seconds))
    return n >= 3600 ? String(format:"%d:%02d:%02d",n/3600,(n/60)%60,n%60) : String(format:"%02d:%02d",n/60,n%60)
}

// The worker is serialized on one private queue. Nothing is served on localhost.
final class Reader {
    var child: Process?
    var input,output:FileHandle?
    let queue=DispatchQueue(label:"local.AgentRail.read",qos:.utility)
    func start() throws {
        let p=Process(), i=Pipe(), o=Pipe()
        p.executableURL=URL(fileURLWithPath:"/usr/bin/python3")
        guard let bridge = Bundle.main.path(forResource:"bridge",ofType:"py") else {
            throw CocoaError(.fileNoSuchFile)
        }
        p.arguments=["-I","-S","-B","-u",bridge]
        p.standardInput=i; p.standardOutput=o; p.standardError=FileHandle.nullDevice
        try p.run()
        child=p; input=i.fileHandleForWriting; output=o.fileHandleForReading
    }
    func read(pid: Int32, pin:String) throws -> Stats {
        if child?.isRunning != true { try start() }
        var req=try JSONSerialization.data(withJSONObject:["pid":Int(pid),"pin":pin])
        req.append(10)
        try input!.write(contentsOf:req)
        var buf=Data()
        while buf.last != 10 {
            let next=output!.availableData
            if next.isEmpty || buf.count>8_000_000 { throw CocoaError(.fileReadCorruptFile) }
            buf.append(next)
        }
        return try JSONDecoder().decode(Stats.self,from:buf)
    }
    func stop() {
        try? input?.close()
        if child?.isRunning == true { child?.terminate() }
        child=nil; output=nil; input=nil
    }
}

final class Model: ObservableObject {
    @Published var language = Language(rawValue: UserDefaults.standard.string(forKey: "language") ?? "") ?? .system
    @Published var stats = Stats.empty
    @Published var error = false
    @Published var pin=UserDefaults.standard.string(forKey:"pinned") ?? ""
    @Published var notes=UserDefaults.standard.dictionary(forKey:"notes") as? [String:String] ?? [:]
    @Published var collapsed=false
    @Published var onlyActive=false
    @Published var expanded:String?
    @Published var draft=""
    @Published var editing:String?
    var resize:()->Void = {}
    var refresh:()->Void = {}
    var reader=Reader()
    var busy=false
    var last=Date.distantPast
    var onStatus:(Int)->Void = {_ in }
    func toggle() { collapsed.toggle(); resize() }
    func choose(_ key:String) {
        pin=key; onlyActive=false; expanded=nil; editing=nil
        UserDefaults.standard.set(key, forKey:"pinned")
        last = .distantPast; refresh()
    }
    func note(_ id:String, _ text:String) {
        let val=String(text.trimmingCharacters(in:.whitespacesAndNewlines).prefix(160))
        notes[id]=val.isEmpty ? nil : val
        UserDefaults.standard.set(notes,forKey:"notes")
        editing=nil
    }
    func poll(_ pid:Int32) {
        guard !busy, Date().timeIntervalSince(last) >= 0.90 else { return }
        busy=true; last=Date()
        let current=pin
        reader.queue.async { [self] in
            let response=try? reader.read(pid:pid,pin:current)
            if response == nil { reader.stop() }
            DispatchQueue.main.async { [self] in
                busy=false
                if pin != current { return }
                if let new=response {
                    if stats.id != new.id { expanded=nil; editing=nil; onlyActive=false }
                    if stats != new { stats=new }
                    if error { error=false }
                    onStatus(new.count)
                } else { error=true }
            }
        }
    }
}
