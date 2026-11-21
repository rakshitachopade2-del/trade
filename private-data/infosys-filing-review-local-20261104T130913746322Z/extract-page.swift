import Foundation
import PDFKit
import AppKit
let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1]))!
let page = doc.page(at: 18)!
print("Page count: \(doc.pageCount)\n" + (page.string ?? ""))
let img = page.thumbnail(of: NSSize(width: 1600, height: 2200), for: .mediaBox)
let rep = NSBitmapImageRep(data: img.tiffRepresentation!)!
try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "/tmp/trade-infosys-page19.png"))
