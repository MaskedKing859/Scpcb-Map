package ru.sooslick.scpcb.events;

import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Set;

public class MapOptions {
    private final Set<String> enabledEvents;

    public MapOptions() {
        this.enabledEvents = new LinkedHashSet<>();
    }

    public MapOptions(Set<String> enabledEvents) {
        this.enabledEvents = new LinkedHashSet<>(enabledEvents);
    }

    public Set<String> getEnabledEvents() {
        return Collections.unmodifiableSet(enabledEvents);
    }

    public boolean isEventEnabled(String eventId) {
        return enabledEvents.contains(eventId);
    }
}
