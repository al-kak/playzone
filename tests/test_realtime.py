from playzone.extensions import socketio
from playzone.models import Room


def register(client, username):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "Password123",
        },
    )
    assert response.status_code == 201, response.get_json()


def events(socket, name):
    return [item for item in socket.get_received() if item["name"] == name]


def test_realtime_chess_room(app, client):
    opponent_client = app.test_client()
    register(client, "white")
    register(opponent_client, "black")

    room = client.post("/api/v1/rooms", json={"public": True}).get_json()["room"]
    assert opponent_client.post("/api/v1/rooms/join", json={"code": room["code"]}).status_code == 200

    white = socketio.test_client(app, flask_test_client=client)
    black = socketio.test_client(app, flask_test_client=opponent_client)
    assert white.is_connected() and black.is_connected()

    white.emit("room:join", {"code": room["code"]})
    black.emit("room:join", {"code": room["code"]})
    states = events(white, "room:state")
    assert states and states[-1]["args"][0]["status"] == "active"

    # Black cannot move while it is White's turn.
    black.emit("room:move", {"code": room["code"], "from": "e7", "to": "e5"})
    errors = events(black, "room:error")
    assert errors and errors[-1]["args"][0]["code"] == "not_your_turn"

    white.emit("room:move", {"code": room["code"], "from": "e2", "to": "e4"})
    states = events(white, "room:state")
    assert states and "4P" in states[-1]["args"][0]["fen"]

    black.emit("room:move", {"code": room["code"], "from": "e7", "to": "e5"})
    states = events(black, "room:state")
    assert states and states[-1]["args"][0]["turn"] == "w"

    white.emit("room:chat", {"code": room["code"], "body": "good luck"})
    chat = events(black, "room:chat")
    assert chat and chat[-1]["args"][0]["body"] == "good luck"

    black.emit("room:resign", {"code": room["code"]})
    states = events(white, "room:state")
    assert states[-1]["args"][0]["status"] == "finished"
    assert states[-1]["args"][0]["result"] == "w_wins"

    white.disconnect()
    black.disconnect()
