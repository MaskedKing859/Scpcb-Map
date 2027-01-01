package ru.sooslick.scpcb.events;

import ru.sooslick.scpcb.map.Map;
import ru.sooslick.scpcb.map.ScpcbRoom;

public interface EventModule {
    String getEventId();

    default void beforeGeneration(Map map) {
    }

    default void afterRoomFill(ScpcbRoom room) {
    }

    default void afterGeneration(Map map) {
    }
}
