package ru.sooslick.scpcb.events;

import ru.sooslick.scpcb.map.Map;

public interface EventModule {
    String getEventId();

    default void beforeGeneration(Map map) {
    }

    default void afterGeneration(Map map) {
    }
}
