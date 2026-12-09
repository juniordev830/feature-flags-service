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
        properties = "feature.flags.admin-token=local-conditional-snapshot-test-only")
class ConditionalSnapshotHttpTest {
    private static final String TOKEN = "local-conditional-snapshot-test-only";
    private static final String REVISION = "X-Snapshot-Revision";
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private final JsonMapper json = new JsonMapper();
    @LocalServerPort int port;

    private HttpResponse<String> call(String method, String path, String body, String revision) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/flags" + path))
                .timeout(Duration.ofSeconds(3)).header("X-Admin-Token", TOKEN);
        if (revision != null) builder.header(REVISION, revision);
        if (body != null) builder.header("Content-Type", "application/json");
        return client.send(builder.method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
    }

    private String revision() throws Exception {
        return call("POST", "/snapshot/preview", "{\"version\":1,\"flags\":{}}", null)
                .headers().firstValue(REVISION).orElseThrow();
    }

    @Test
    void revisionsFollowMutationsButNotReadOnlyOrEmptyOperations() throws Exception {
        String start = revision();
        assertEquals(200, call("POST", "/snapshot/validate", "{\"version\":1,\"flags\":{}}", null).statusCode());
        assertEquals(200, call("POST", "/snapshot/import", "{\"version\":1,\"flags\":{}}", start).statusCode());
        assertEquals(start, revision());

        assertEquals(200, call("POST", "/bulk", "{\"demo.audit-scope\":true}", null).statusCode());
        String afterBulk = revision();
        assertNotEquals(start, afterBulk);
        assertEquals(200, call("PUT", "/demo.audit-scope/rollout", "{\"percentage\":45}", null).statusCode());
        String afterRollout = revision();
        assertNotEquals(afterBulk, afterRollout);
        assertEquals(204, call("DELETE", "/demo.audit-scope", null, null).statusCode());
        assertNotEquals(afterRollout, revision());
    }

    @Test
    void stalePreviewLeavesFlagsAndAuditUntouchedAndCanBeRetried() throws Exception {
        String snapshot = """
                {"version":1,"flags":{"demo.release":{"enabled":true,"rolloutPercentage":75}}}
                """;
        var preview = call("POST", "/snapshot/preview", snapshot, null);
        assertEquals(200, preview.statusCode());
        String old = preview.headers().firstValue(REVISION).orElseThrow();
        assertEquals(old, call("POST", "/snapshot/preview", snapshot, null)
                .headers().firstValue(REVISION).orElseThrow());
        assertEquals(200, call("PUT", "/demo.release", "{\"enabled\":false}", null).statusCode());
        String existingFlags = call("GET", "/snapshot", null, null).body();
        String existingAudit = call("GET", "/audit", null, null).body();

        assertEquals(412, call("POST", "/snapshot/import", snapshot, old).statusCode());
        assertEquals(existingFlags, call("GET", "/snapshot", null, null).body());
        assertEquals(existingAudit, call("GET", "/audit", null, null).body());

        String next = call("POST", "/snapshot/preview", snapshot, null).headers().firstValue(REVISION).orElseThrow();
        assertNotEquals(old, next);
        assertEquals(200, call("POST", "/snapshot/import", snapshot, next).statusCode());
        var restored = json.readTree(call("GET", "/snapshot", null, null).body()).get("flags").get("demo.release");
        assertTrue(restored.get("enabled").asBoolean());
        assertEquals(75, restored.get("rolloutPercentage").asInt());
        assertEquals(412, call("POST", "/snapshot/import", snapshot, next).statusCode());
        assertEquals(200, call("POST", "/snapshot/import", snapshot, null).statusCode());
    }
}
