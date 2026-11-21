package ru.sooslick.scpcb.server;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;

public class ScpWebHandler implements HttpHandler {
    private static final Path FRONTEND_ROOT = Paths.get(ServerProperties.FRONTEND_PATH)
            .toAbsolutePath().normalize();

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        if (!"GET".equalsIgnoreCase(exchange.getRequestMethod())) {
            send(exchange, 405, "text/plain; charset=utf-8",
                    "Method not allowed.".getBytes(StandardCharsets.UTF_8));
            return;
        }

        String requestPath = exchange.getRequestURI().getPath();
        if (requestPath == null || requestPath.isEmpty() || "/".equals(requestPath))
            requestPath = "/index.html";

        Path requestedFile = FRONTEND_ROOT.resolve(requestPath.substring(1)).normalize();
        if (!requestedFile.startsWith(FRONTEND_ROOT) || !Files.isRegularFile(requestedFile)) {
            send(exchange, 404, "text/plain; charset=utf-8", "404.".getBytes(StandardCharsets.UTF_8));
            return;
        }

        byte[] content = Files.readAllBytes(requestedFile);
        send(exchange, 200, contentType(requestedFile), content);
    }

    private String contentType(Path file) {
        String name = file.getFileName().toString().toLowerCase(Locale.ROOT);
        if (name.endsWith(".html"))
            return "text/html; charset=utf-8";
        if (name.endsWith(".css"))
            return "text/css; charset=utf-8";
        if (name.endsWith(".js"))
            return "text/javascript; charset=utf-8";
        if (name.endsWith(".svg"))
            return "image/svg+xml";
        if (name.endsWith(".png"))
            return "image/png";
        if (name.endsWith(".gif"))
            return "image/gif";
        if (name.endsWith(".ico"))
            return "image/x-icon";
        return "application/octet-stream";
    }

    private void send(HttpExchange exchange, int status, String contentType, byte[] content) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", contentType);
        exchange.sendResponseHeaders(status, content.length);
        try (var responseBody = exchange.getResponseBody()) {
            responseBody.write(content);
        }
    }
}
