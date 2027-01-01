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

let structuredValues = [
    #"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"#,
    #"(?<!\d)1[3-9]\d{9}(?!\d)"#,
    #"(?<!\d)\d{17}[\dXx](?!\d)"#,
    #"(?i)\b(?:sk-|gh[pousr]_|vkt_|AKIA|eyJ)[A-Za-z0-9_./+-]{4,}"#,
    #"(?i)\b(?:[a-z0-9-]+\.)+(?:internal|corp|local|lan)\b"#,
    #"(?<!\d)(?:10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)\d{1,3}\.\d{1,3}(?!\d)"#,
    #"\b(?=[A-Za-z0-9]{20,}\b)(?=[A-Za-z0-9]*[A-Za-z])(?=[A-Za-z0-9]*\d)[A-Za-z0-9]+\b"#
].compactMap { try? NSRegularExpression(pattern: $0) }
let credentialLabel = #"authorization|(?:api|access|client|app|private)[ _-]?(?:key|secret)|(?:access[ _-]?|refresh[ _-]?)?token|(?:set-)?cookie|password|secret|密码|密钥|令牌|凭证"#
let identityLabel = #"full name|name|e-?mail(?: address)?|phone(?: number)?|mobile(?: number)?|employee(?:[ _-]?id)?|account(?:[ _-]?id)?|user[ _-]?(?:name|id)|手机号|电话号码|工号|邮箱|身份证(?:号)?|姓名|登录账号|账号|账户"#
let sensitiveLabel = "(?:\(credentialLabel)|\(identityLabel))"
let standaloneLabel = try! NSRegularExpression(pattern: "^(?i:\(sensitiveLabel))\\s*:?$")
let inlineLabel = try! NSRegularExpression(pattern: "^(?i:\(sensitiveLabel))\\s*[:=]\\s*(\\S.*?)\\s*$")
let credentialField = try! NSRegularExpression(pattern: "^(?i:(?:\(credentialLabel)))\\s*:?$")
let credentialInURL = try! NSRegularExpression(pattern:
    #"(?i)[?&#](?:[a-z0-9_-]*?(?:token|secret|password|credential|auth|signature)|key|(?:[a-z0-9]+[_-])+key|session[_-]?id|code|sig)=([^\s&#"'<>]+)"#)
let bearerValue = try! NSRegularExpression(pattern: #"(?i)\bbearer\s+([A-Za-z0-9._~+/\-=]{8,})(?![A-Za-z0-9._~+/\-=])"#)
let ordinaryURL = try! NSRegularExpression(pattern:
    #"(?i)^(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#][^\s]*)?$"#)
let identifierValue = try! NSRegularExpression(pattern: #"^(?:\d{4,18}|@[\w.-]{2,64}|[A-Za-z][\w.-]{1,62}(?:[_.-][A-Za-z0-9]+|\d{2,}))$"#)
let personField = try! NSRegularExpression(pattern: #"(?i)^(?:full name|name|姓名)\s*:?$"#)
let personValue = try! NSRegularExpression(pattern: #"^(?:\p{Han}{2,4}|[\p{Lu}][\p{Ll}'’-]+(?: [\p{Lu}][\p{Ll}'’-]+){1,3})$"#)
let alreadyMasked = try! NSRegularExpression(pattern: #"^[•●*…]{2,}\d{0,4}$"#)
let inlineNumericIdentity = try! NSRegularExpression(pattern: "^(?i:(?:\(identityLabel)))\\s+(\\d{4,18})$")
let productLabelPattern = #"^(.+?\b(?:sandbox|studio|toolkit|runtime|console|dashboard|browser|editor|platform))"#
let productDocumentationTitle = try! NSRegularExpression(pattern: productLabelPattern +
    #"(?:\s+(?:documentation|user guide)|\s*(?:使用文档|使用指南|产品文档|技术文档))\s*$"#,
    options: [.caseInsensitive])
let clippedDocumentationTitle = try! NSRegularExpression(pattern: productLabelPattern +
    #"\s*(?:使用文|使用指|产品文|技术文)\p{Han}?\s*$"#, options: [.caseInsensitive])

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
func appendRegion(_ box: CGRect, kind: String, padding: Int = 8) {
    let x = max(0, Int(floor(Double(box.minX) * Double(image.width))) - padding)
    let y = max(0, Int(floor((1 - Double(box.maxY)) * Double(image.height))) - padding)
    let right = min(image.width, Int(ceil(Double(box.maxX) * Double(image.width))) + padding)
    let bottom = min(image.height, Int(ceil((1 - Double(box.minY)) * Double(image.height))) + padding)
    if right > x && bottom > y {
        regions.append(["x": x, "y": y, "width": right - x, "height": bottom - y,
                        "mode": "solid", "kind": kind])
    }
}

func match(_ pattern: NSRegularExpression, in text: String) -> NSTextCheckingResult? {
    pattern.firstMatch(in: text, range: NSRange(text.startIndex..<text.endIndex, in: text))
}

func actualValue(_ value: String) -> Bool {
    let text = value.trimmingCharacters(in: .whitespacesAndNewlines)
    return !text.isEmpty && !text.hasPrefix("请输入") &&
        !["enter value", "your password", "your email", "n/a", "none", "null"].contains(text.lowercased()) &&
        match(alreadyMasked, in: text) == nil &&
        text.contains(where: { $0.isLetter || $0.isNumber })
}

let tagger = NLTagger(tagSchemes: [.nameType])
func personalNames(in text: String) -> [NSRange] {
    // Use multi-word entities here. Single-token identities are detected
    // using field context so a title or menu label cannot become a value.
    guard text.split(whereSeparator: \.isWhitespace).count >= 2 else { return [] }
    tagger.string = text
    var names: [NSRange] = []
    tagger.enumerateTags(in: text.startIndex..<text.endIndex, unit: .word, scheme: .nameType,
                         options: [.omitWhitespace, .omitPunctuation, .joinNames]) { tag, range in
        if tag == .personalName && text[range].split(whereSeparator: \.isWhitespace).count >= 2 {
            names.append(NSRange(range, in: text))
        }
        return true
    }
    return names
}

func distanceToFieldValue(label: CGRect, candidate: CGRect) -> CGFloat? {
    let height = max(label.height, candidate.height)
    let horizontalUnit = height * CGFloat(image.height) / CGFloat(image.width)
    let rightGap = candidate.minX - label.maxX
    if abs(label.midY - candidate.midY) < height * 0.55 && rightGap >= 0 && rightGap < horizontalUnit * 6 {
        return rightGap / horizontalUnit
    }
    let downGap = label.minY - candidate.maxY
    let alignment = abs(candidate.minX - label.minX)
    if downGap >= 0 && downGap < height && alignment < horizontalUnit {
        return 6 + downGap / height + alignment / horizontalUnit
    }
    return nil
}

let recognized = (request.results ?? []).compactMap { observation -> (candidate: VNRecognizedText, text: String, box: CGRect)? in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    let text = candidate.string.folding(options: [.widthInsensitive], locale: Locale(identifier: "en_US_POSIX"))
    return (candidate, text, observation.boundingBox)
}
let recognizedLabels = Set(recognized.map { $0.text.trimmingCharacters(in: .whitespaces) })

func corroboratedProductLabel(in text: String, box: CGRect) -> NSRange? {
    let complete = match(productDocumentationTitle, in: text)
    let clipped = box.maxX >= 0.98 ? match(clippedDocumentationTitle, in: text) : nil
    guard let title = complete ?? clipped,
          let range = Range(title.range(at: 1), in: text) else { return nil }
    let label = String(text[range])
    // A separate product label corroborates the documentation context.
    // A name recognized on its own still needs protection there and in the title.
    guard recognizedLabels.contains(label), personalNames(in: label).isEmpty else { return nil }
    if complete == nil {
        // At the right edge OCR can substitute or omit the final character.
        // Another complete heading must corroborate that clipped observation.
        guard recognizedLabels.contains(where: { other in
            guard let match = match(productDocumentationTitle, in: other),
                  let prefix = Range(match.range(at: 1), in: other) else { return false }
            return other[prefix] == label
        }) else { return nil }
    }
    return title.range(at: 1)
}

for (index, item) in recognized.enumerated() {
    maxTextLength = max(maxTextLength, item.text.count)
    let textRange = NSRange(item.text.startIndex..<item.text.endIndex, in: item.text)
    var matches = structuredValues.flatMap { pattern in
        pattern.matches(in: item.text, range: textRange).map(\.range)
    }
    for pattern in [inlineLabel, inlineNumericIdentity, bearerValue, credentialInURL] {
        for result in pattern.matches(in: item.text, range: textRange) {
            let range = result.range(at: 1)
            if let valueRange = Range(range, in: item.text), actualValue(String(item.text[valueRange])) {
                matches.append(range)
            }
        }
    }
    let isURL = match(ordinaryURL, in: item.text) != nil
    if !isURL && matches.isEmpty {
        let names = personalNames(in: item.text)
        if !names.isEmpty {
            let productLabel = corroboratedProductLabel(in: item.text, box: item.box)
            matches.append(contentsOf: names.filter { $0 != productLabel })
        }
    }
    for range in Set(matches) {
        // Match normalized punctuation while asking Vision for the original
        // glyph coordinates. Fall back to the observation for a confirmed value.
        let original = item.candidate.string
        if original.utf16.count == item.text.utf16.count,
           let originalRange = Range(range, in: original),
           let rectangle = try? item.candidate.boundingBox(for: originalRange) {
            appendRegion(rectangle.boundingBox, kind: "sensitive_text", padding: 3)
        } else {
            appendRegion(item.box, kind: "sensitive_text")
        }
    }
    if item.text.count >= 64 && matches.isEmpty && !isURL {
        warnings.insert("unclassified_text_block")
    }
    if match(standaloneLabel, in: item.text) != nil {
        let explicit = item.text.trimmingCharacters(in: .whitespaces).hasSuffix(":")
        let isCredential = match(credentialField, in: item.text) != nil
        let isPersonField = match(personField, in: item.text) != nil
        let nearest = recognized.enumerated().compactMap { candidateIndex, candidate -> (CGRect, CGFloat)? in
            guard candidateIndex != index,
                  match(standaloneLabel, in: candidate.text) == nil,
                  actualValue(candidate.text),
                  let distance = distanceToFieldValue(label: item.box, candidate: candidate.box) else { return nil }
            let shapedValue = match(identifierValue, in: candidate.text) != nil ||
                (isPersonField && match(personValue, in: candidate.text) != nil)
            guard shapedValue || (explicit && (isCredential || distance < 6)) else { return nil }
            return (candidate.box, distance)
        }.min { $0.1 < $1.1 }
        if let nearest {
            appendRegion(nearest.0, kind: "sensitive_label_value")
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
                             "scanner_version": 6]
guard let bytes = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]),
      let output = String(data: bytes, encoding: .utf8) else {
    fputs("Could not serialize masks\n", stderr)
    exit(1)
}
print(output)
