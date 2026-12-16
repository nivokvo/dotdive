import Foundation

// dotdive-mac-recipe run|plan|verify [--id ID]
// Exit codes: 0 verified, 2 unverified, 64 usage error, 1 internal error.

func usage() -> Never {
    FileHandle.standardError.write(Data("""
    usage: dotdive-mac-recipe run [--id ID]     open a fresh sample in TextEdit (background) and verify it
           dotdive-mac-recipe verify --id ID    verify only; never opens
           dotdive-mac-recipe plan [--id ID]    print what would happen; no side effects
    ID: 8-32 chars of a-z0-9. No paths or commands are accepted.

    """.utf8))
    exit(64)
}

var args = Array(CommandLine.arguments.dropFirst())
guard let cmd = args.first, ["run", "verify", "plan"].contains(cmd) else { usage() }
args.removeFirst()
var id: String?
while !args.isEmpty {
    guard args.removeFirst() == "--id", !args.isEmpty, id == nil else { usage() }
    id = args.removeFirst()
}
if let i = id, !Recipe.validID(i) {
    FileHandle.standardError.write(Data("invalid id\n".utf8)); exit(64)
}
if cmd == "verify" && id == nil { usage() }
let plan = Recipe.plan(id: id ?? Recipe.newID())

do {
    switch cmd {
    case "plan":
        print("{\"id\":\"\(plan.id)\",\"marker\":\"\(plan.marker)\",\"file\":\"\(plan.fileURL.path)\",\"dry_run\":true}")
        exit(0)
    case "verify":
        let r = Recipe.verifyOnly(plan: plan, verifier: { Platform.verify($0) })
        print(r.json); exit(r.status == .verified ? 0 : 2)
    default:
        let r = try Recipe.run(plan: plan, opener: { Platform.openInTextEdit($0) }, verifier: { Platform.verify($0) })
        print(r.json); exit(r.status == .verified ? 0 : 2)
    }
} catch {
    FileHandle.standardError.write(Data("error: \(error)\n".utf8)); exit(1)
}
