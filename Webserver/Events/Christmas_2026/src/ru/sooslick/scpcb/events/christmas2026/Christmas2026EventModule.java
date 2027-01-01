package ru.sooslick.scpcb.events.christmas2026;

import ru.sooslick.scpcb.events.EventModule;
import ru.sooslick.scpcb.map.ScpcbRoom;

public class Christmas2026EventModule implements EventModule {
    @Override
    public String getEventId() {
        return "Christmas_2026";
    }

    @Override
    public void afterRoomFill(ScpcbRoom room) {
        if (!"room4info".equals(room.roomTemplate.name))
            return;

        room.createItem();
        room.createItem();
    }
}
