import SwiftUI
import AppKit

let accent = Color(nsColor:.systemIndigo)
let card = Color(nsColor:.controlBackgroundColor)
let faint = Color.primary.opacity(0.06)

struct ContextMeter: View {
    let language: Language
    let window: ContextWindow?
    var main = false
    @Environment(\.colorScheme) private var scheme

    private var title: String { language.text(main ? "主对话上下文" : "上下文") }
    private var context: ContextWindow? { window?.valid == true ? window : nil }
    private var hint: String {
        context.map(language.contextDetails) ?? language.text("暂无数据")
    }
    private var tint: Color {
        switch context?.fraction ?? 0 {
        case 0.9...:
            return scheme == .dark ? Color(red: 1, green: 0.49, blue: 0.48) :
                Color(red: 0.78, green: 0.13, blue: 0.20)
        case 0.75...:
            return scheme == .dark ? .orange : Color(red: 0.63, green: 0.35, blue: 0.01)
        default:
            return scheme == .dark ? Color(red: 0.62, green: 0.63, blue: 1) : accent
        }
    }
    private func short(_ count: Int) -> String {
        for (scale, unit) in [(1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")] where count >= scale {
            let n = Double(count) / Double(scale)
            return String(format: "%.1f", n).replacingOccurrences(of: ".0", with: "") + unit
        }
        return String(count)
    }
    var body: some View {
        VStack(spacing: 5) {
            HStack(spacing: 6) {
                Text(title).fontWeight(main ? .medium : .regular)
                if let context {
                    Text("\(short(context.used)) / \(short(context.limit))")
                        .foregroundStyle(.secondary)
                    Spacer(minLength: 0)
                    Text(language.remaining(context.percentLeft))
                        .fontWeight(.semibold).foregroundStyle(tint)
                } else {
                    Spacer(minLength: 0)
                    Text(language.text("暂无数据")).foregroundStyle(.secondary)
                }
            }.font(.system(size: main ? 12 : 11)).monospacedDigit()
                .lineLimit(1).minimumScaleFactor(0.8)
            if let context {
                GeometryReader { proxy in
                    Capsule().fill(Color.primary.opacity(0.1))
                        .overlay(alignment: .leading) {
                            Capsule().fill(tint)
                                .frame(width: proxy.size.width * context.fraction)
                        }
                }.frame(height: main ? 6 : 4)
            }
        }.contentShape(Rectangle()).help(hint)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(title).accessibilityValue(hint)
    }
}

struct IconButton:View {
    var symbol:String
    var hint:String
    var color:Color = .secondary
    var action:()->Void
    var body:some View {
        Button(action:action){
            Image(systemName:symbol).font(.system(size:13,weight:.medium))
                .foregroundStyle(color).frame(width:26,height:26)
                .background(Color.clear,in:RoundedRectangle(cornerRadius:7))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).help(hint).accessibilityLabel(hint)
    }
}
struct AgentRow:View {
    @ObservedObject var model:Model
    let agent:Agent
    @FocusState private var typing:Bool
    var open:Bool { model.expanded==agent.id }
    var a:Agent { agent }
    var note:String? { model.notes[a.id] }
    func time(_ t:Double)->String {
        Date(timeIntervalSince1970:t).formatted(.dateTime.hour().minute().second())
    }
    var body:some View {
        VStack(alignment:.leading,spacing:10) {
            Button {
                model.editing=nil
                model.expanded=open ? nil : a.id
            } label:{
                VStack(alignment:.leading,spacing:8){
                    HStack(spacing:7) {
                        if a.depth>1 { Image(systemName:"arrow.turn.down.right").foregroundStyle(.secondary) }
                        Text(a.name == "未命名任务" ? model.t(a.name) : a.name).font(.system(size:14,weight:.semibold)).lineLimit(1)
                        Spacer(minLength:4)
                        HStack(spacing:5) {
                            Circle().fill(a.tone).frame(width:6,height:6)
                            Text(model.t(a.label)).font(.system(size:11,weight:.medium))
                        }.foregroundStyle(a.tone).padding(.horizontal,7).padding(.vertical,4)
                            .background(a.tone.opacity(0.10),in:Capsule())
                        Image(systemName:open ? "chevron.up":"chevron.down").font(.system(size:10,weight:.semibold)).foregroundStyle(.secondary)
                    }
                    Text(note ?? (a.task == "未命名任务" ? model.t(a.task) : a.task)).font(.system(size:13)).lineLimit(open ? nil : 2)
                        .multilineTextAlignment(.leading).fixedSize(horizontal:false,vertical:true)
                    HStack(spacing:5) {
                        Image(systemName:"timer")
                        Text(clock(a.elapsed)).monospacedDigit()
                        Spacer()
                        Image(systemName:"square.stack.3d.up")
                        Text(compact(a.tokens)+" tokens").monospacedDigit().help(a.tokens?.formatted() ?? model.t("等待上报"))
                    }.font(.system(size:12)).foregroundStyle(.secondary)
                    if a.active && a.activity != "执行中" {
                        Text(model.t("最近活动")+" · "+model.t(a.activity)).font(.system(size:11)).foregroundStyle(.secondary)
                    }
                    ContextMeter(language:model.language,window:a.context)
                }.frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle())
            }.buttonStyle(.plain)
            if open {
                Divider()
                HStack(spacing:6){
                    Text(a.path.isEmpty && a.task == "未命名任务" ? model.t(a.task) : (a.path.isEmpty ? a.task : a.path)).font(.system(size:11,design:.monospaced)).textSelection(.enabled)
                    Spacer(minLength:2)
                    IconButton(symbol:"pencil",hint:model.t("编辑本地任务备注"),color:accent) {
                        model.draft=note ?? ""; model.editing=a.id; typing=true
                    }
                }
                if model.editing==a.id {
                    HStack {
                        TextField(model.t("输入备注，留空可清除"),text:$model.draft).focused($typing)
                            .onSubmit{model.note(a.id,model.draft)}.onExitCommand{model.editing=nil}
                        Button(model.t("保存")){model.note(a.id,model.draft)}.controlSize(.small)
                    }
                }
                HStack {
                    Text(time(a.started)+" – "+(a.ended.map(time) ?? (a.active ? model.t("现在"):"—")))
                    Spacer()
                    Text((a.tokens?.formatted() ?? "—")+" tokens")
                }.monospacedDigit().lineLimit(1).minimumScaleFactor(0.8)
            }
        }.font(.system(size:11)).padding(13)
            .background(card,in:RoundedRectangle(cornerRadius:13))
            .overlay(RoundedRectangle(cornerRadius:13).stroke(open ? accent.opacity(0.48):faint,lineWidth:1))
            .padding(.leading,CGFloat(min(3,max(0,a.depth-1)))*10)
    }
}

struct Dashboard:View {
    @ObservedObject var model:Model
    var s:Stats {model.stats}
    var title:String { s.id.isEmpty ? model.t(s.title) : model.chatTitle(s.title) }
    var current:[Agent] { model.onlyActive ? s.agents.filter(\.active):s.agents }
    func metric(_ title:String,_ number:String,_ color:Color = .primary)->some View {
        VStack(alignment:.leading,spacing:4){
            Text(title).font(.system(size:11)).foregroundStyle(.secondary)
            Text(number).font(.system(size:19,weight:.semibold,design:.rounded))
                .monospacedDigit().foregroundStyle(color).lineLimit(1).minimumScaleFactor(0.7)
        }.frame(maxWidth:.infinity,alignment:.leading)
    }
    var header:some View {
        HStack(spacing:6){
            Image(systemName:"point.3.connected.trianglepath.dotted").foregroundStyle(accent).font(.system(size:17,weight:.semibold))
            Text(model.t("子 Agent")).font(.system(size:16,weight:.semibold))
            Spacer()
            IconButton(symbol:model.pin.isEmpty ? "pin":"pin.fill",hint:model.pin.isEmpty ? model.t("固定此对话"):model.t("恢复跟随 Codex"),color:model.pin.isEmpty ? .secondary:accent) {
                model.choose(model.pin.isEmpty ? s.id:"")
            }.disabled(s.id.isEmpty && model.pin.isEmpty)
            IconButton(symbol:"sidebar.right",hint:model.t("收起到右侧")) { model.toggle() }
        }
    }
    var picker:some View {
        Menu{
            Button((model.pin.isEmpty ? "✓  " : "")+model.t("自动跟随 Codex")){model.choose("")}
            Divider()
            Section(model.t("固定到最近对话")) {
                ForEach(s.choices){ c in
                    Button((c.id==model.pin ? "✓  ":"")+String(model.chatTitle(c.title).prefix(34))+"  ·  "+c.id.suffix(5)){ model.choose(c.id) }
                }
            }
        } label:{
            HStack(spacing:7){
                Image(systemName:"bubble.left.and.text.bubble.right")
                Text(title).lineLimit(1).truncationMode(.tail)
                Spacer(minLength:0)
                Image(systemName:"chevron.up.chevron.down").font(.system(size:10,weight:.bold))
            }.foregroundStyle(.primary).font(.system(size:12)).padding(.horizontal,10).frame(height:33)
                .background(faint,in:RoundedRectangle(cornerRadius:9)).contentShape(Rectangle())
        }.menuStyle(.button).buttonStyle(.plain).menuIndicator(.hidden).help(title+" · "+model.t("点击切换或固定对话"))
    }
    var empty:some View {
        VStack(spacing:11){
            Image(systemName:model.error ? "exclamationmark.triangle":"point.3.connected.trianglepath.dotted")
                .font(.system(size:28,weight:.light)).foregroundStyle(.secondary)
            Text(model.error ? model.t("暂时无法读取本地记录") : (s.id.isEmpty ? title : (model.onlyActive ? model.t("没有正在运行的任务"):model.t("此对话暂无子 Agent"))))
                .font(.system(size:14,weight:.medium))
            Text(model.error ? model.t("正在重试，请检查 Codex 和本机 Python 3。") : (s.id.isEmpty ? model.t("可从上方菜单选择已保存的对话。") : (model.onlyActive ? model.t("点击「全部」查看已结束的任务。"):model.t("Codex 分派任务后，进度会自动显示在这里。"))))
                .font(.system(size:12)).foregroundStyle(.secondary).multilineTextAlignment(.center).lineSpacing(3)
        }.padding(.horizontal,32).frame(maxWidth:.infinity,maxHeight:.infinity)
    }
    var body:some View {
        GeometryReader { proxy in
            content(short: proxy.size.height < 460)
        }
    }
    func content(short: Bool) -> some View {
        VStack(spacing:0){
            VStack(spacing:short ? 7:11) {
                header
                picker
                ContextMeter(language:model.language,window:model.error ? nil : s.context,main:true)
                    .padding(.horizontal,3)
                HStack(spacing:6){
                    metric(model.t("子 Agent"),String(s.agents.count))
                    metric(model.t("运行 / 等待"),String(s.count),s.count>0 ? .blue:.primary)
                    metric(model.t("总 Tokens"),compact(s.usage)+(s.agents.contains{$0.tokens==nil} && s.usage != nil ? "+":""))
                        .help(model.t("子 Agent 累计用量，含缓存输入，不含主对话。+ 表示部分尚未上报。"))
                }.padding(.horizontal,3)
            }.padding(.horizontal,16).padding(.vertical,short ? 8:14)
            Divider()
            HStack{
                Text(model.t("任务")).font(.system(size:12,weight:.semibold))
                Spacer()
                Picker("",selection:$model.onlyActive){
                    Text(model.t("全部")).tag(false)
                    Text(model.t("进行中")).tag(true)
                }.pickerStyle(.segmented).controlSize(.small).labelsHidden().frame(width:122)
            }.padding(.horizontal,16).padding(.vertical,short ? 5:10)
            if current.isEmpty || model.error { empty }
            else {
                ScrollView {
                    LazyVStack(spacing:10) {
                        ForEach(current){a in AgentRow(model:model,agent:a) }
                    }.padding(.horizontal,13).padding(.vertical,2).padding(.bottom,10)
                }.id(s.id)
            }
            Divider()
            HStack(spacing:6){
                Circle().fill(model.error ? Color.orange:Color(nsColor:.systemGreen)).frame(width:6,height:6)
                Text(model.error ? model.t("重新连接中") : (s.mode=="pin" ? model.t("已固定对话"):(s.mode=="live" ? model.t("跟随 Codex"):model.t("最近活跃对话"))))
                Spacer()
                Text(model.t("本地只读 · 1 秒刷新"))
            }.font(.system(size:11)).foregroundStyle(.secondary).padding(.horizontal,16).frame(height:short ? 26:35)
        }.frame(maxWidth:.infinity,maxHeight:.infinity).background(Color(nsColor:.windowBackgroundColor))
    }
}

private struct CollapsedRail: View {
    @ObservedObject var model: Model

    private var context: ContextWindow? {
        model.error ? nil : model.stats.context
    }

    private var hint: String {
        var result = model.t("展开子 Agent 面板")
        result += " · " + model.t("进行中") + " " + String(model.stats.count)
        if let window = context {
            result += "\n" + model.t("主对话上下文")
            result += " · " + model.language.remaining(window.percentLeft)
        }
        return result
    }

    private var contextColor: Color {
        let ratio = context?.fraction ?? 0
        if ratio >= 0.9 { return .red }
        if ratio >= 0.75 { return .orange }
        return accent
    }

    var body: some View {
        Button(action: model.toggle) {
            VStack(spacing: 6) {
                Image(systemName: "sidebar.right").font(.system(size: 15))
                Text(String(model.stats.count))
                    .font(.system(size: 13, weight: .bold, design: .rounded))
                if let window = context, window.valid {
                    Text(window.percentLeft)
                        .font(.system(size: 11, weight: .semibold, design: .rounded))
                        .lineLimit(1).minimumScaleFactor(0.8)
                        .foregroundStyle(contextColor)
                }
            }
            .foregroundStyle(accent)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(card)
            .contentShape(Rectangle())
        }.buttonStyle(.plain).help(hint)
    }
}

struct Root: View {
    @ObservedObject var model: Model
    var body: some View {
        Group {
            if model.collapsed {
                CollapsedRail(model: model)
            } else {
                Dashboard(model: model)
            }
        }.clipShape(RoundedRectangle(cornerRadius: 17))
         .overlay(RoundedRectangle(cornerRadius: 17).strokeBorder(Color.primary.opacity(0.12), lineWidth: 1))
    }
}
