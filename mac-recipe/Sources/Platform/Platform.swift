import AppKit
import ApplicationServices
import Foundation

// The real side effects: one NSWorkspace open, and a read-only Accessibility check.
// Neither prompts for permission, sends keys, closes anything, or touches the network.

enum Platform {
    static let bundleID = "com.apple.TextEdit"

    /// One background open of our own file in TextEdit. Waits for the reply up to `timeout` seconds.
    static func openInTextEdit(_ file: URL, timeout: TimeInterval = 10) -> OpenOutcome {
        guard let app = NSWorkspace.shared.urlForApplication(withBundleIdentifier: bundleID) else {
            return .callbackError("TextEdit not found")
        }
        let cfg = NSWorkspace.OpenConfiguration()
        cfg.activates = false
        cfg.addsToRecentItems = false
        let sem = DispatchSemaphore(value: 0)
        var result: OpenOutcome = .callbackTimeout
        let lock = NSLock()
        NSWorkspace.shared.open([file], withApplicationAt: app, configuration: cfg) { _, err in
            lock.lock()
            result = err.map { .callbackError(String(describing: ($0 as NSError).code)) } ?? .callbackOK
            lock.unlock()
            sem.signal()
        }
        _ = sem.wait(timeout: .now() + timeout)
        lock.lock(); defer { lock.unlock() }
        return result
    }

    static func attr(_ el: AXUIElement, _ name: String) -> (CFTypeRef?, AXError) {
        var v: CFTypeRef?
        let e = AXUIElementCopyAttributeValue(el, name as CFString, &v)
        return (v, e)
    }

    /// Find our window in TextEdit via Accessibility and confirm its text holds the marker.
    /// Reads only the document URL of TextEdit windows to find ours; text is read from our window alone.
    static func verify(_ p: Plan, timeout: TimeInterval = 8) -> VerifyOutcome {
        // Check without prompting: the options dictionary is deliberately not passed.
        guard AXIsProcessTrusted() else { return .unverified(reason: "accessibility_not_granted") }
        let deadline = Date().addingTimeInterval(timeout)
        var last = "textedit_not_running"
        repeat {
            let apps = NSRunningApplication.runningApplications(withBundleIdentifier: bundleID)
            if apps.isEmpty { last = "textedit_not_running" }
            for app in apps {
                let el = AXUIElementCreateApplication(app.processIdentifier)
                let (wins, err) = attr(el, kAXWindowsAttribute)
                if err == .apiDisabled || err == .notImplemented { return .unverified(reason: "accessibility_unavailable") }
                guard err == .success, let arr = wins as? [AXUIElement] else {
                    last = "windows_unreadable_ax_error_\(err.rawValue)"; continue
                }
                if arr.isEmpty { last = "no_windows_visible_to_ax"; continue }
                last = "document_window_not_found"
                for w in arr {
                    let doc = attr(w, kAXDocumentAttribute).0 as? String
                    guard let by = Recipe.windowMatches(documentURL: doc, plan: p) else { continue }
                    // Visible requires an explicit "not minimized"; unknown is not enough.
                    guard let minimized = attr(w, kAXMinimizedAttribute).0 as? Bool else { last = "minimized_state_unknown"; continue }
                    if minimized { last = "window_minimized"; continue }
                    guard let text = findText(w, depth: 0) else { last = "marker_text_not_readable"; continue }
                    if Recipe.textHasMarker(text, plan: p) { return .verified(matchedBy: by) }
                    last = "marker_not_in_window_text"
                }
            }
            Thread.sleep(forTimeInterval: 0.25)
        } while Date() < deadline
        return .unverified(reason: last)
    }

    static func findText(_ el: AXUIElement, depth: Int) -> String? {
        if depth > 5 { return nil }
        if (attr(el, kAXRoleAttribute).0 as? String) == kAXTextAreaRole,
           let s = attr(el, kAXValueAttribute).0 as? String { return s }
        guard let kids = attr(el, kAXChildrenAttribute).0 as? [AXUIElement] else { return nil }
        for k in kids { if let s = findText(k, depth: depth + 1) { return s } }
        return nil
    }
}
