import Foundation
import CoreGraphics
import CoreVideo
import Vision

// Pipe protocol: read packed RGB frames at the supplied display aspect, write each
// grayscale mask as little-endian width/height followed by tightly packed rows.
let args = CommandLine.arguments
guard args.count == 3, let width = Int(args[1]), let height = Int(args[2]) else { exit(2) }
let input = FileHandle.standardInput
let output = FileHandle.standardOutput
let sequence = VNSequenceRequestHandler()
let request = VNGeneratePersonSegmentationRequest()
request.qualityLevel = .accurate
request.outputPixelFormat = kCVPixelFormatType_OneComponent8
let color = CGColorSpaceCreateDeviceRGB()

func getFrame(_ bytes: Int) throws -> Data? {
    var data = Data()
    while data.count < bytes {
        guard let block = try input.read(upToCount: bytes - data.count), !block.isEmpty else {
            if data.isEmpty { return nil }
            throw CocoaError(.fileReadCorruptFile)
        }
        data.append(block)
    }
    return data
}

func mask(_ rgb: Data) throws {
    guard let provider = CGDataProvider(data: rgb as CFData),
          let image = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 24,
                              bytesPerRow: width * 3, space: color,
                              bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.none.rawValue),
                              provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)
    else { throw CocoaError(.fileReadCorruptFile) }
    try sequence.perform([request], on: image, orientation: .up)
    guard let result = request.results?.first?.pixelBuffer else { throw CocoaError(.fileReadUnknown) }
    CVPixelBufferLockBaseAddress(result, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(result, .readOnly) }
    let w = CVPixelBufferGetWidth(result), h = CVPixelBufferGetHeight(result)
    let stride = CVPixelBufferGetBytesPerRow(result)
    guard let base = CVPixelBufferGetBaseAddress(result) else { throw CocoaError(.fileReadUnknown) }
    var data = Data(capacity: 8 + w * h)
    for dimension in [w,h] {
        var n = UInt32(dimension).littleEndian
        withUnsafeBytes(of: &n) { data.append(contentsOf: $0) }
    }
    for y in 0..<h { data.append(base.advanced(by: y*stride).assumingMemoryBound(to: UInt8.self), count: w) }
    try output.write(contentsOf: data)
}

do {
    while let frame = try getFrame(width * height * 3) {
        try autoreleasepool { try mask(frame) }
    }
} catch {
    FileHandle.standardError.write(Data("Portrait matte: \(error)\n".utf8))
    exit(1)
}
