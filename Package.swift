// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "BarrageBattalion",
    platforms: [.macOS(.v13), .iOS(.v17)],
    products: [
        .library(name: "SimCore", targets: ["SimCore"]),
        .executable(name: "autoplay", targets: ["Autoplay"]),
    ],
    targets: [
        .target(name: "SimCore"),
        .executableTarget(name: "Autoplay", dependencies: ["SimCore"]),
        .testTarget(name: "SimCoreTests", dependencies: ["SimCore"]),
    ]
)
