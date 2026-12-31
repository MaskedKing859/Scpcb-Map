package ru.sooslick.scpcb.events;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.stream.Stream;

public class EventRegistry {
    public static final String EVENTS_DIR = "Events";
    private static final Pattern EVENT_ID = Pattern.compile("^[A-Za-z]+_[0-9]{4}$");

    public record EventManifest(String id, String name, String description, boolean enabledByDefault,
                                String moduleClass, Path directory) {
    }

    private static final List<EventManifest> manifests = loadManifests();

    public static List<EventManifest> getManifests() {
        return Collections.unmodifiableList(manifests);
    }

    public static MapOptions resolveOptions(Set<String> requestedEvents) {
        Set<String> enabled = new LinkedHashSet<>();
        for (EventManifest manifest : manifests) {
            if (manifest.enabledByDefault()
                    || (requestedEvents != null && requestedEvents.contains(manifest.id()))) {
                enabled.add(manifest.id());
            }
        }
        return new MapOptions(enabled);
    }

    public static MapOptions resolveOptions(String eventParameter) {
        Set<String> requested = new LinkedHashSet<>();
        if (eventParameter != null) {
            for (String value : eventParameter.split(",")) {
                requested.add(value.trim());
            }
        }
        return resolveOptions(requested);
    }

    public static List<EventModule> getActiveModules(MapOptions options) {
        List<EventModule> modules = new ArrayList<>();
        for (EventManifest manifest : manifests) {
            if (!options.isEventEnabled(manifest.id()) || manifest.moduleClass() == null
                    || manifest.moduleClass().isBlank()) {
                continue;
            }
            try {
                Class<?> type = Class.forName(manifest.moduleClass());
                if (!EventModule.class.isAssignableFrom(type)) {
                    throw new IllegalArgumentException("Event module does not implement EventModule");
                }
                EventModule module = (EventModule) type.getDeclaredConstructor().newInstance();
                modules.add(module);
            } catch (ReflectiveOperationException | RuntimeException e) {
                throw new IllegalArgumentException(
                        "Unable to load event module " + manifest.moduleClass() + " for " + manifest.id(), e);
            }
        }
        return modules;
    }

    public static String toJson() {
        StringBuilder json = new StringBuilder("[");
        boolean comma = false;
        for (EventManifest manifest : manifests) {
            if (comma)
                json.append(",");
            json.append("{\"id\":\"").append(escape(manifest.id()))
                    .append("\",\"name\":\"").append(escape(manifest.name()))
                    .append("\",\"description\":\"").append(escape(manifest.description()))
                    .append("\",\"enabledByDefault\":").append(manifest.enabledByDefault())
                    .append("}");
            comma = true;
        }
        return json.append("]").toString();
    }

    private static List<EventManifest> loadManifests() {
        Path eventsPath = Paths.get(EVENTS_DIR).toAbsolutePath().normalize();
        if (!Files.isDirectory(eventsPath))
            return Collections.emptyList();

        List<EventManifest> result = new ArrayList<>();
        try (Stream<Path> directories = Files.list(eventsPath)) {
            directories.filter(Files::isDirectory)
                    .filter(path -> EVENT_ID.matcher(path.getFileName().toString()).matches())
                    .sorted()
                    .forEach(path -> {
                        Path manifestPath = path.resolve("addon.properties");
                        if (!Files.isRegularFile(manifestPath))
                            return;
                        Properties properties = new Properties();
                        try {
                            properties.load(Files.newBufferedReader(manifestPath, StandardCharsets.UTF_8));
                        } catch (IOException e) {
                            throw new IllegalArgumentException("Unable to read " + manifestPath, e);
                        }
                        String id = path.getFileName().toString();
                        result.add(new EventManifest(
                                id,
                                properties.getProperty("name", id),
                                properties.getProperty("description", ""),
                                Boolean.parseBoolean(properties.getProperty("enabled", "false")),
                                properties.getProperty("module", "").trim(),
                                path
                        ));
                    });
        } catch (IOException e) {
            throw new IllegalArgumentException("Unable to scan " + eventsPath, e);
        }
        return Collections.unmodifiableList(result);
    }

    private static String escape(String value) {
        if (value == null)
            return "";
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
