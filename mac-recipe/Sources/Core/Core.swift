import Foundation

// Core logic for the DotDive Mac recipe. No AppKit here, so everything in this
// file can be tested offline with injected open/verify steps.

public enum Status: String { case verified, unverified }

public enum OpenOutcome: Equatable {
    case callbackOK          // NSWorkspace reported success (not proof of anything)
    case callbackError(String)
    case callbackTimeout     // reply lost: the open may or may not have happened
    case skippedReplay       // this id was already attempted; we never reopen
}

public enum VerifyOutcome: Equatable {
    case verified(matchedBy: String)
    case unverified(reason: String)
}

public struct Plan {
    public let id: String
    public let marker: String
    public let fileName: String
    public let baseDir: URL
    public var fileURL: URL { baseDir.appendingPathComponent(fileName) }
    public var claimURL: URL { baseDir.appendingPathComponent("claim-\(id)") }
}

public struct Report {
    public var status: Status
    public var reason: String
    public var plan: Plan
    public var attempted: Bool        // did THIS invocation call open
    public var replay: Bool           // id was already claimed by an earlier invocation
    public var openOutcome: OpenOutcome
    public var matchedBy: String?

    public var json: String {
        var o: [String: Any] = [
            "status": status.rawValue,
            "reason": reason,
            "id": plan.id,
            "marker": plan.marker,
            "file": plan.fileURL.path,
            "app": "com.apple.TextEdit",
            "open_attempted_now": attempted,
            "replay": replay,
            "open_callback": Report.describe(openOutcome),
        ]
        if let m = matchedBy { o["matched_by"] = m }
        let d = try! JSONSerialization.data(withJSONObject: o, options: [.sortedKeys])
        return String(data: d, encoding: .utf8)!
    }

    static func describe(_ o: OpenOutcome) -> String {
        switch o {
        case .callbackOK: return "ok"
        case .callbackError(let m): return "error: \(m)"
        case .callbackTimeout: return "timeout"
        case .skippedReplay: return "skipped"
        }
    }
}

public enum Recipe {
    public static let idPattern = "\\A[a-z0-9]{8,32}\\z"

    /// Ids are the only caller-controlled input. They become part of a file name,
    /// so only a short lowercase alphanumeric token is accepted.
    public static func validID(_ s: String) -> Bool {
        s.range(of: idPattern, options: .regularExpression) != nil
    }

    public static func newID() -> String {
        String(UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased().prefix(16))
    }

    public static func defaultBaseDir() -> URL {
        // Resolve symlinks (/var -> /private/var) so it matches what TextEdit reports.
        URL(fileURLWithPath: NSTemporaryDirectory()).resolvingSymlinksInPath()
            .appendingPathComponent("dotdive-mac-recipe", isDirectory: true)
    }

    public static func plan(id: String, baseDir: URL = defaultBaseDir()) -> Plan {
        precondition(validID(id), "invalid id")
        return Plan(id: id, marker: "DOTDIVE-SAMPLE-\(id)", fileName: "dotdive-sample-\(id).txt", baseDir: baseDir)
    }

    public static func contents(_ p: Plan) -> String {
        "\(p.marker)\nTemporary sample created by DotDive mac-recipe. Safe to delete.\n"
    }

    /// True only when the window's AXDocument is exactly our file. No title fallback:
    /// a title can be shared by another document, whose text we must never read.
    public static func windowMatches(documentURL: String?, plan p: Plan) -> String? {
        if let d = documentURL, let u = URL(string: d), u.isFileURL,
           u.resolvingSymlinksInPath().path == p.fileURL.resolvingSymlinksInPath().path {
            return "document"
        }
        return nil
    }

    /// The marker must appear as an exact line, so a longer id cannot satisfy a shorter one.
    public static func textHasMarker(_ text: String, plan p: Plan) -> Bool {
        text.components(separatedBy: .newlines).contains(p.marker)
    }

    /// Atomically claim the id. Returns false if another invocation already did.
    static func claim(_ p: Plan) throws -> Bool {
        try FileManager.default.createDirectory(at: p.baseDir, withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        let fd = open(p.claimURL.path, O_WRONLY | O_CREAT | O_EXCL, 0o600)
        if fd < 0 {
            if errno == EEXIST { return false }
            throw NSError(domain: NSPOSIXErrorDomain, code: Int(errno))
        }
        close(fd)
        return true
    }

    static func writeSample(_ p: Plan) throws {
        let fd = open(p.fileURL.path, O_WRONLY | O_CREAT | O_EXCL, 0o600)
        if fd < 0 { throw NSError(domain: NSPOSIXErrorDomain, code: Int(errno)) }
        let data = Array(contents(p).utf8)
        let n = write(fd, data, data.count)
        close(fd)
        if n != data.count { throw NSError(domain: NSPOSIXErrorDomain, code: Int(EIO)) }
    }

    /// Open once, then verify independently. The open is at-most-once per id:
    /// the claim is taken before the open, and a claimed id is never reopened,
    /// whatever happened to the earlier reply.
    public static func run(plan p: Plan,
                           opener: (URL) -> OpenOutcome,
                           verifier: (Plan) -> VerifyOutcome) throws -> Report {
        let fresh = try claim(p)
        var outcome = OpenOutcome.skippedReplay
        if fresh {
            try writeSample(p)
            outcome = opener(p.fileURL)
        }
        return finish(p, fresh: fresh, outcome: outcome, verifier: verifier)
    }

    /// Verify only: never writes, never opens.
    public static func verifyOnly(plan p: Plan, verifier: (Plan) -> VerifyOutcome) -> Report {
        let claimed = FileManager.default.fileExists(atPath: p.claimURL.path)
        if !claimed {
            return Report(status: .unverified, reason: "id_not_opened_by_this_recipe", plan: p,
                          attempted: false, replay: false, openOutcome: .skippedReplay, matchedBy: nil)
        }
        return finish(p, fresh: false, outcome: .skippedReplay, verifier: verifier)
    }

    static func finish(_ p: Plan, fresh: Bool, outcome: OpenOutcome,
                       verifier: (Plan) -> VerifyOutcome) -> Report {
        // Verification runs even when the open reply was an error or never came:
        // the document may be there anyway, and only the app state decides.
        switch verifier(p) {
        case .verified(let by):
            return Report(status: .verified, reason: "marker_visible_in_textedit", plan: p,
                          attempted: fresh, replay: !fresh, openOutcome: outcome, matchedBy: by)
        case .unverified(let why):
            return Report(status: .unverified, reason: why, plan: p,
                          attempted: fresh, replay: !fresh, openOutcome: outcome, matchedBy: nil)
        }
    }
}
