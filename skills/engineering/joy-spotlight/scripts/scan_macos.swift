#!/usr/bin/env swift
// OCR candidate masks for macOS. Never print recognized text or image metadata.
import Foundation
import ImageIO
import NaturalLanguage
import Vision

guard CommandLine.arguments.count == 2 else {
    fputs("Usage: swift scan_macos.swift <image>\n", stderr)
    exit(2)
}

let path = CommandLine.arguments[1]
let url = URL(fileURLWithPath: path)
guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
    fputs("Could not read image\n", stderr)
    exit(1)
}

let patterns = [
    #"(?i)\b(?:authorization|bearer|api[ _-]?key|app[ _-]?secret|client[ _-]?secret|cookie|token|password|secret|access[ _-]?key)\b"#,
    #"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"#,
    #"(?<!\d)1[3-9]\d{9}(?!\d)"#,
    #"(?i)\b(?:sk-|gh[pousr]_|vkt_|AKIA|eyJ)[A-Za-z0-9_./+-]{4,}"#,
    #"(?i)[?&#](?:[a-z0-9_-]*?(?:token|secret|password|credential|auth|signature)|key|(?:[a-z0-9]+[_-])+key|session[_-]?id|code|sig)="#,
    #"(?i)\b(?:[a-z0-9-]+\.)+(?:internal|corp|local|lan)\b"#,
    #"(?<!\d)(?:10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)\d{1,3}\.\d{1,3}(?!\d)"#,
    #"\b(?=[A-Za-z0-9]{20,}\b)(?=[A-Za-z0-9]*[A-Za-z])(?=[A-Za-z0-9]*\d)[A-Za-z0-9]+\b"#,
    #"(?:手机号|工号|邮箱|身份证|姓名|账号|账户|密钥|凭证)"#
].compactMap { try? NSRegularExpression(pattern: $0) }
let labelPatterns = [
    #"(?i)\b(?:name|email|phone|mobile|employee|account|user|message|chat|inbox)\b"#,
    #"(?:手机号|工号|邮箱|身份证|姓名|账号|账户|消息|聊天|收件箱)"#
].compactMap { try? NSRegularExpression(pattern: $0) }
let ordinaryURLPatterns = [
    #"(?i)^(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:/[^?#\s]*)?$"#
].compactMap { try? NSRegularExpression(pattern: $0) }

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.recognitionLanguages = ["zh-Hans", "en-US"]
let faceRequest = VNDetectFaceRectanglesRequest()
let barcodeRequest = VNDetectBarcodesRequest()
do {
    try VNImageRequestHandler(cgImage: image).perform([request, faceRequest, barcodeRequest])
} catch {
    fputs("OCR failed\n", stderr)
    exit(1)
}

var regions: [[String: Any]] = []
var warnings = Set<String>()
var maxTextLength = 0
func appendRegion(_ box: CGRect, kind: String) {
    let padding = 8
    let x = max(0, Int(floor(Double(box.minX) * Double(image.width))) - padding)
    let y = max(0, Int(floor((1 - Double(box.maxY)) * Double(image.height))) - padding)
    let right = min(image.width, Int(ceil(Double(box.maxX) * Double(image.width))) + padding)
    let bottom = min(image.height, Int(ceil((1 - Double(box.minY)) * Double(image.height))) + padding)
    if right > x && bottom > y {
        regions.append(["x": x, "y": y, "width": right - x, "height": bottom - y,
                        "mode": "solid", "kind": kind])
    }
}

func matches(_ text: String, patterns: [NSRegularExpression]) -> Bool {
    // Vision may read an ASCII URL separator as fullwidth punctuation.
    let normalized = text.folding(options: [.widthInsensitive], locale: Locale(identifier: "en_US_POSIX"))
    let range = NSRange(normalized.startIndex..<normalized.endIndex, in: normalized)
    return patterns.contains(where: { $0.firstMatch(in: normalized, range: range) != nil })
}

func containsPersonalName(_ text: String) -> Bool {
    let tagger = NLTagger(tagSchemes: [.nameType])
    tagger.string = text
    var found = false
    tagger.enumerateTags(in: text.startIndex..<text.endIndex, unit: .word,
                         scheme: .nameType,
                         options: [.omitWhitespace, .omitPunctuation, .joinNames]) { tag, _ in
        if tag == .personalName {
            found = true
            return false
        }
        return true
    }
    return found
}

func isNearbyValue(label: CGRect, candidate: CGRect) -> Bool {
    let sameRow = abs(label.midY - candidate.midY) < max(label.height, candidate.height) * 1.5 &&
        candidate.minX >= label.minX && candidate.minX - label.maxX < 0.25
    let justBelow = candidate.maxY <= label.minY && label.minY - candidate.maxY < 0.08 &&
        abs(candidate.minX - label.minX) < 0.25
    return sameRow || justBelow
}

let recognized: [(text: String, box: CGRect)] = (request.results ?? []).compactMap { observation in
    guard let text = observation.topCandidates(1).first?.string else { return nil }
    return (text, observation.boundingBox)
}
for (index, item) in recognized.enumerated() {
    maxTextLength = max(maxTextLength, item.text.count)
    if matches(item.text, patterns: patterns) || containsPersonalName(item.text) {
        appendRegion(item.box, kind: "sensitive_text")
    }
    if item.text.count >= 64 && !matches(item.text, patterns: ordinaryURLPatterns) {
        warnings.insert("unclassified_text_block")
    }
    if matches(item.text, patterns: labelPatterns) {
        appendRegion(item.box, kind: "sensitive_label")
        for (candidateIndex, candidate) in recognized.enumerated()
            where candidateIndex != index && isNearbyValue(label: item.box, candidate: candidate.box) {
            appendRegion(candidate.box, kind: "sensitive_label_value")
        }
    }
}
for observation in faceRequest.results ?? [] {
    appendRegion(observation.boundingBox, kind: "face")
}
for observation in barcodeRequest.results ?? [] {
    appendRegion(observation.boundingBox, kind: "barcode")
}
let result: [String: Any] = ["width": image.width, "height": image.height,
                             "regions": regions, "warnings": Array(warnings).sorted(),
                             "coverage": ["sensitive_text", "personal_names",
                                          "label_values", "faces", "barcodes"],
                             "max_text_length": maxTextLength,
                             "scanner_version": 4]
guard let bytes = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]),
      let output = String(data: bytes, encoding: .utf8) else {
    fputs("Could not serialize masks\n", stderr)
    exit(1)
}
print(output)
