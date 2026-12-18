import Foundation
import CoreGraphics
import ImageIO
let dir=URL(fileURLWithPath:"AppIcon.iconset")
try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
let color=CGColorSpaceCreateDeviceRGB()
for n in [16,32,128,256,512] {
    for scale in [1,2] {
        let w=n*scale
        let c=CGContext(data:nil,width:w,height:w,bitsPerComponent:8,bytesPerRow:0,space:color,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
        c.scaleBy(x:CGFloat(w)/1024,y:CGFloat(w)/1024)
        let tile=CGPath(roundedRect:CGRect(x:90,y:90,width:844,height:844),cornerWidth:193,cornerHeight:193,transform:nil)
        c.saveGState()
        c.setShadow(offset:CGSize(width:0,height:-14),blur:32,color:CGColor(gray:0,alpha:0.24))
        c.addPath(tile);c.fillPath();c.restoreGState()
        c.addPath(tile);c.clip()
        let gradient=CGGradient(colorsSpace:color,colors:[CGColor(red:0.40,green:0.46,blue:1,alpha:1),CGColor(red:0.25,green:0.13,blue:0.74,alpha:1)] as CFArray,locations:nil)!
        c.drawLinearGradient(gradient,start:CGPoint(x:120,y:920),end:CGPoint(x:880,y:100),options:[.drawsBeforeStartLocation,.drawsAfterEndLocation])
        c.setStrokeColor(CGColor(gray:1,alpha:0.96)); c.setLineCap(.round);c.setLineJoin(.round)
        c.setLineWidth(54)
        c.move(to:CGPoint(x:300,y:648));c.addLine(to:CGPoint(x:512,y:344));c.addLine(to:CGPoint(x:724,y:648));c.strokePath()
        c.setFillColor(CGColor(gray:1,alpha:1))
        for (x,y) in [(300,648),(724,648),(512,344)] {
            c.fillEllipse(in:CGRect(x:x-98,y:y-98,width:196,height:196))
        }
        c.setFillColor(CGColor(red:0.56,green:0.99,blue:0.88,alpha:1))
        c.fillEllipse(in:CGRect(x:452,y:588,width:120,height:120))
        let path=dir.appendingPathComponent("icon_\(n)x\(n)"+(scale==1 ? "":"@2x")+".png")
        let dest=CGImageDestinationCreateWithURL(path as CFURL,"public.png" as CFString,1,nil)!
        CGImageDestinationAddImage(dest,c.makeImage()!,nil)
        precondition(CGImageDestinationFinalize(dest))
    }
}
func block(_ tag:String,_ payload:Data)->Data {
    var data=Data(tag.utf8),size=UInt32(8+payload.count).bigEndian
    withUnsafeBytes(of:&size){data.append(contentsOf:$0)}
    data.append(payload)
    return data
}
var icons=Data()
for (n,typ,ret) in [(16,"icp4","ic11"),(32,"icp5","ic12"),(128,"ic07","ic13"),(256,"ic08","ic14"),(512,"ic09","ic10")] {
    for (ext,key) in [("",typ),("@2x",ret)] {
        let image=try Data(contentsOf:dir.appendingPathComponent("icon_\(n)x\(n)"+ext+".png"))
        icons.append(block(key,image))
    }
}
try block("icns",icons).write(to:URL(fileURLWithPath:"AppIcon.icns"))
