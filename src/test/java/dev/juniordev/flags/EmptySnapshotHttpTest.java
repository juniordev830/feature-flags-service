package dev.juniordev.flags;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "feature.flags.admin-token=local-demo-token-for-nonproduction-test-only")
class EmptySnapshotHttpTest {
    private static final String TOKEN = "local-demo-token-for-nonproduction-test-only";
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private final JsonMapper json = new JsonMapper();
    @LocalServerPort int port;

    private HttpResponse<String> call(String method, String path, String body) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/flags" + path))
                .timeout(Duration.ofSeconds(3)).header("X-Admin-Token", TOKEN);
        if (body != null) builder.header("Content-Type", "application/json");
        return client.send(builder.method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void exportedEmptySnapshotRoundTripsWithoutChangingFlagsOrAudit() throws Exception {
        var exported = call("GET", "/snapshot", null);
        assertEquals(200, exported.statusCode());
        assertEquals(0, json.readTree(exported.body()).get("flags").size());
        assertEquals(200, call("PUT", "/demo.keep", "{\"enabled\":true}").statusCode());

        String originalFlags = call("GET", "/snapshot", null).body();
        String originalAudit = call("GET", "/audit", null).body();
        var validated = call("POST", "/snapshot/validate", exported.body());
        assertEquals(200, validated.statusCode());
        assertEquals(0, json.readTree(validated.body()).get("imported").asInt());
        assertEquals(0, json.readTree(validated.body()).get("names").size());

        var previewed = call("POST", "/snapshot/preview", exported.body());
        assertEquals(200, previewed.statusCode());
        var preview = json.readTree(previewed.body());
        assertEquals(0, preview.get("changes").size());
        for (String field : new String[] {"created", "updated", "unchanged"}) {
            assertEquals(0, preview.get("summary").get(field).asInt());
        }

        var imported = call("POST", "/snapshot/import", exported.body());
        assertEquals(200, imported.statusCode());
        assertEquals(json.readTree(validated.body()), json.readTree(imported.body()));
        assertEquals(originalFlags, call("GET", "/snapshot", null).body());
        assertEquals(originalAudit, call("GET", "/audit", null).body());
    }
}
