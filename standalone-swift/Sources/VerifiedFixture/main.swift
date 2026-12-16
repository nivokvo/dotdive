import Foundation
import CoreFoundation

enum Bad: Error { case input }
func nextFrame(_ src:FileHandle,limit:Int) throws -> Data {
 var bytes=Data()
 while bytes.count < limit {
  let r=try src.read(upToCount:1) ?? Data()
  if r.isEmpty{throw Bad.input}
  if r.first==10{return bytes}
  bytes.append(contentsOf:r)
 }
 throw Bad.input
}
func parse(_ data:Data)throws->(String,String) {
 guard let row=try JSONSerialization.jsonObject(with:data) as? [String:Any],
       Set(row.keys)==Set(["version","id","op"]),
       let canonical=try? JSONSerialization.data(withJSONObject:row,options:[.sortedKeys]),canonical==data,
       let version=row["version"] as? NSNumber, CFGetTypeID(version) != CFBooleanGetTypeID(),
       String(cString:version.objCType) != "d",version.intValue==1,
       let id=row["id"] as? String,
       id.range(of:"\\A[a-z0-9_-]{1,48}\\z",options:.regularExpression) != nil,
       let op=row["op"] as? String, ["fixture.read","fixture.once","fixture.no_witness"].contains(op) else {throw Bad.input}
 return (id,op)
}
func out(_ value:[String:Any]) {
 guard let data=try? JSONSerialization.data(withJSONObject:value,options:[.sortedKeys]),data.count<=512 else {return}
 FileHandle.standardOutput.write(data+Data([10]))
}
do {
 let (id,op)=try parse(nextFrame(.standardInput,limit:4096))
 var target=0
 let reply:[String:Any]
 switch op {
 case "fixture.read": reply=["version":1,"id":id,"result":"observed","fixture_count":target]
 case "fixture.once":
   target+=1
   reply=["version":1,"id":id,"result":"verified_fixture","fixture_count":target]
 default:
   reply=["version":1,"id":id,"result":"unknown"]
 }
 out(reply)
} catch {
 out(["version":1,"result":"refused"])
}
