import UIKit
import SwiftUI
import MetalKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting s: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: nil, sessionRole: s.role)
        c.delegateClass = SceneDelegate.self
        return c
    }
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let ws = scene as? UIWindowScene else { return }
        let w = UIWindow(windowScene: ws)
        w.rootViewController = GameViewController()
        w.makeKeyAndVisible()
        window = w
    }
}

/// Reports touches immediately, without the movement threshold of a pan recognizer.
final class DragRecognizer: UIGestureRecognizer {
    var onBegin: () -> Void = {}
    var onMove: (CGFloat) -> Void = { _ in }
    private var touch: UITouch?
    private var x0: CGFloat = 0

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        guard touch == nil, let t = touches.first else { return }
        touch = t; x0 = t.location(in: view).x
        onBegin()
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) {
        guard let t = touch, touches.contains(t) else { return }
        onMove(t.location(in: view).x - x0)
    }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) { end(touches) }
    private func end(_ touches: Set<UITouch>) {
        if let t = touch, touches.contains(t) { touch = nil; state = .failed }
    }
    override func reset() { touch = nil }
    override func canPrevent(_ g: UIGestureRecognizer) -> Bool { false }
    override func canBePrevented(by g: UIGestureRecognizer) -> Bool { false }
}

final class GameViewController: UIViewController {
    private var game: Game!
    private let model = GameModel()

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        let mtk = MTKView(frame: view.bounds, device: MTLCreateSystemDefaultDevice())
        mtk.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        mtk.preferredFramesPerSecond = 60
        // Render a little under native resolution; the difference is hard to see in motion.
        mtk.contentScaleFactor = min(2, UIScreen.main.scale)
        view.addSubview(mtk)
        game = Game(view: mtk, model: model)

        let host = UIHostingController(rootView: Overlay(m: model))
        host.view.backgroundColor = .clear
        host.view.frame = view.bounds
        host.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        addChild(host); view.addSubview(host.view); host.didMove(toParent: self)

        let drag = DragRecognizer()
        drag.cancelsTouchesInView = false
        drag.delaysTouchesEnded = false
        drag.onBegin = { [unowned self] in self.game.dragBegan() }
        drag.onMove = { [unowned self] dx in self.game.dragged(Float(dx / max(1, self.view.bounds.width))) }
        view.addGestureRecognizer(drag)
    }

    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { .all }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .portrait }
}
