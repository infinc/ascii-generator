//  tests/vectors.json と RoomCrypto.swift を照合する。
//  実行: ios/BLEChat/Tests/run.sh

import Foundation

struct Room: Decodable {
    let name: String
    let password: String
    let room_id_hex: String
    let service_uuid: String
    let advert_name: String
}

struct Vectors: Decodable { let rooms: [Room] }

let path = CommandLine.arguments[1]
let vectors = try JSONDecoder().decode(Vectors.self, from: Data(contentsOf: URL(fileURLWithPath: path)))

var failures = 0
func check(_ label: String, _ got: String, _ want: String) {
    if got != want {
        print("FAIL \(label): got \(got), want \(want)")
        failures += 1
    }
}

for r in vectors.rooms {
    check("roomIdHex(\(r.name))", RoomCrypto.roomIdHex(roomName: r.name, roomPassword: r.password), r.room_id_hex)
    check("serviceUUID(\(r.name))",
          RoomCrypto.serviceUUID(roomName: r.name, roomPassword: r.password).uuidString.lowercased(),
          r.service_uuid)
    check("advertName(\(r.name))", RoomCrypto.advertName(roomName: r.name, roomPassword: r.password), r.advert_name)
}

print(failures == 0 ? "ok: \(vectors.rooms.count) rooms" : "\(failures) failure(s)")
exit(failures == 0 ? 0 : 1)
