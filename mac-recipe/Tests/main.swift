import Foundation

var failures = 0
var count = 0
func check(_ cond: Bool, _ name: String, line: Int = #line) {
    count += 1
    if !cond { failures += 1; print("FAIL line \(line): \(name)") }
}

let base = FileManager.default.temporaryDirectory
    .appendingPathComponent("dotdive-mac-recipe-test-\(UUID().uuidString)")
defer { try? FileManager.default.removeItem(at: base) }

// --- id validation: the only caller-controlled input
for ok in ["abcdefgh", "a1b2c3d4e5f6a7b8", String(repeating: "z", count: 32)] { check(Recipe.validID(ok), "valid \(ok)") }
for bad in ["", "short", "../etc/passwd", "abc/defgh12", "ABCDEFGH", "abcdefgh\n", "abcdefgh12\n", "abcdefgh12\n\n", "\nabcdefgh12", "abcdefg h", "abcdefgh;ls",
            String(repeating: "a", count: 33), "ключ-ключ-ключ", "abcdefgh.txt", "~abcdefgh", "-rf-abcdef"] {
    check(!Recipe.validID(bad), "invalid \(bad.debugDescription)")
}
check(Recipe.validID(Recipe.newID()), "generated id valid")
check(Recipe.newID() != Recipe.newID(), "generated ids differ")

// --- plan stays inside the base dir
let p0 = Recipe.plan(id: "abcdef123456", baseDir: base)
check(p0.fileURL.deletingLastPathComponent().path == base.path, "file inside base dir")
check(p0.marker == "DOTDIVE-SAMPLE-abcdef123456", "marker format")
check(!FileManager.default.fileExists(atPath: base.path), "plan has no side effects")

// --- window / text matching
let p1 = Recipe.plan(id: "match0001", baseDir: base)
check(Recipe.windowMatches(documentURL: p1.fileURL.absoluteString, plan: p1) == "document", "match by document")
check(Recipe.windowMatches(documentURL: nil, plan: p1) == nil, "no document URL: no match (no title fallback)")
check(Recipe.windowMatches(documentURL: "file:///other/dotdive-sample-match0001.txt", plan: p1) == nil, "other file with same name is not a match")
check(Recipe.windowMatches(documentURL: Recipe.plan(id: "match00012", baseDir: base).fileURL.absoluteString, plan: p1) == nil, "longer id is not a match")
check(Recipe.windowMatches(documentURL: "file:///tmp/other.txt", plan: p1) == nil, "other doc no match")
check(Recipe.windowMatches(documentURL: "not a url", plan: p1) == nil, "garbage url no match")
check(Recipe.textHasMarker("DOTDIVE-SAMPLE-match0001\nrest", plan: p1), "marker line")
check(Recipe.textHasMarker("x\r\nDOTDIVE-SAMPLE-match0001", plan: p1), "marker later line crlf")
check(!Recipe.textHasMarker("DOTDIVE-SAMPLE-match00012\n", plan: p1), "longer marker is not a match")
check(!Recipe.textHasMarker("", plan: p1), "empty text")
check(!Recipe.textHasMarker("see DOTDIVE-SAMPLE-match0001 inline", plan: p1), "inline mention is not a match")

// --- run: happy path, opener once, file written 0600 with marker
final class Counter { var n = 0; let l = NSLock(); func inc() { l.lock(); n += 1; l.unlock() } }
let p2 = Recipe.plan(id: "happy0001", baseDir: base)
let c2 = Counter()
let r2 = try Recipe.run(plan: p2, opener: { _ in c2.inc(); return .callbackOK }, verifier: { _ in .verified(matchedBy: "document") })
check(r2.status == .verified && r2.attempted && !r2.replay && c2.n == 1, "happy path")
let text2 = try String(contentsOf: p2.fileURL, encoding: .utf8)
check(Recipe.textHasMarker(text2, plan: p2), "file holds marker")
let perms = (try FileManager.default.attributesOfItem(atPath: p2.fileURL.path)[.posixPermissions] as? NSNumber)?.intValue
check(perms == 0o600, "file mode 0600")
check(r2.json.contains("\"status\":\"verified\"") && r2.json.contains("\"open_attempted_now\":true"), "json fields")

// --- same id again: never reopen, even if the first run was unverified
let p3 = Recipe.plan(id: "again0001", baseDir: base)
let c3 = Counter()
let a = try Recipe.run(plan: p3, opener: { _ in c3.inc(); return .callbackOK }, verifier: { _ in .unverified(reason: "accessibility_not_granted") })
let b = try Recipe.run(plan: p3, opener: { _ in c3.inc(); return .callbackOK }, verifier: { _ in .unverified(reason: "accessibility_not_granted") })
check(a.status == .unverified && a.reason == "accessibility_not_granted", "unverified without AX")
check(b.replay && !b.attempted && b.openOutcome == .skippedReplay, "second run is a replay")
check(c3.n == 1, "opener called exactly once across two runs")

// --- lost reply: open "times out", we still verify, and a retry does not reopen
let p4 = Recipe.plan(id: "lost00001", baseDir: base)
let c4 = Counter()
let l1 = try Recipe.run(plan: p4, opener: { _ in c4.inc(); return .callbackTimeout }, verifier: { _ in .verified(matchedBy: "document") })
check(l1.status == .verified && l1.openOutcome == .callbackTimeout, "lost reply but document visible")
let l2 = try Recipe.run(plan: p4, opener: { _ in c4.inc(); return .callbackTimeout }, verifier: { _ in .verified(matchedBy: "document") })
check(l2.replay && c4.n == 1, "retry after lost reply does not reopen")

// --- opener says OK but nothing is visible: not verified
let p5 = Recipe.plan(id: "liar00001", baseDir: base)
let l5 = try Recipe.run(plan: p5, opener: { _ in .callbackOK }, verifier: { _ in .unverified(reason: "document_window_not_found") })
check(l5.status == .unverified && l5.openOutcome == .callbackOK, "open ok is not verification")

// --- opener error: unverified unless the app state proves otherwise
let p6 = Recipe.plan(id: "error0001", baseDir: base)
let l6 = try Recipe.run(plan: p6, opener: { _ in .callbackError("boom") }, verifier: { _ in .unverified(reason: "textedit_not_running") })
check(l6.status == .unverified && l6.json.contains("error: boom"), "open error reported")

// --- concurrent runs with one id: one open
let p7 = Recipe.plan(id: "race00001", baseDir: base)
let c7 = Counter()
let g = DispatchGroup()
for _ in 0..<8 {
    DispatchQueue.global().async(group: g) {
        _ = try? Recipe.run(plan: p7, opener: { _ in c7.inc(); Thread.sleep(forTimeInterval: 0.05); return .callbackOK },
                            verifier: { _ in .unverified(reason: "x") })
    }
}
g.wait()
check(c7.n == 1, "8 concurrent runs, one open (got \(c7.n))")

// --- verify-only never opens and refuses unknown ids
let p8 = Recipe.plan(id: "never0001", baseDir: base)
var verifierCalled = false
let v1 = Recipe.verifyOnly(plan: p8, verifier: { _ in verifierCalled = true; return .verified(matchedBy: "document") })
check(v1.status == .unverified && v1.reason == "id_not_opened_by_this_recipe" && !verifierCalled && !v1.attempted, "verify-only on unknown id")
check(!FileManager.default.fileExists(atPath: p8.fileURL.path), "verify-only wrote nothing")
let v2 = Recipe.verifyOnly(plan: p4, verifier: { _ in .verified(matchedBy: "document") })
check(v2.status == .verified && !v2.attempted && c4.n == 1, "verify-only after run")

// --- pre-existing sample file for a fresh claim is an error, not an overwrite
let p9 = Recipe.plan(id: "exists001", baseDir: base)
try FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
try "keep me".write(to: p9.fileURL, atomically: true, encoding: .utf8)
var threw = false
do { _ = try Recipe.run(plan: p9, opener: { _ in XCTFailOpen(); return .callbackOK }, verifier: { _ in .unverified(reason: "x") }) } catch { threw = true }
func XCTFailOpen() { check(false, "must not open when write failed") }
check(threw, "existing file is not overwritten")
check((try? String(contentsOf: p9.fileURL, encoding: .utf8)) == "keep me", "existing file untouched")

print("\(count - failures)/\(count) checks passed")
exit(failures == 0 ? 0 : 1)
