package ru.sooslick.scpcb.server;

import com.sun.net.httpserver.HttpExchange;
import ru.sooslick.scpcb.events.EventRegistry;

import java.io.IOException;

public class ScpEventsHandler extends AbstractRatedHandler {
    @Override
    protected void respond(HttpExchange httpExchange) throws IOException {
        answer(httpExchange, EventRegistry.toJson(), 200);
    }
}
