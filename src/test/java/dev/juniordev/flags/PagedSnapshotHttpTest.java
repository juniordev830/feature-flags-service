package dev.juniordev.flags;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import tools.jackson.databind.ObjectMapper;

import java.util.TreeMap;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class PagedSnapshotHttpTest {
    private static final String SNAPSHOT = "/api/flags/snapshot";
    private static final String REVISION = "X-Snapshot-Revision";
    private static final String NEXT_AFTER = "X-Snapshot-Next-After";
    private static final String TOKEN = "fixture-paged-snapshot-token-0123456789";
    private static final ObjectMapper JSON = new ObjectMapper();

    private MockMvc server() {
        FlagController controller = new FlagController();
        ReflectionTestUtils.setField(controller, "adminToken", TOKEN);
        return MockMvcBuilders.standaloneSetup(controller).build();
    }

    private String batch(int first, int end) {
        var flags = new TreeMap<String, FlagController.SnapshotFlag>();
        for (int i = first; i < end; i++) {
            flags.put("fixture.%03d".formatted(i), new FlagController.SnapshotFlag(i % 2 == 0, i % 101));
        }
        return JSON.writeValueAsString(new FlagController.SnapshotExport(1, flags));
    }

    private void importPage(MockMvc target, String body) throws Exception {
        target.perform(post(SNAPSHOT + "/validate").header("X-Admin-Token", TOKEN)
                .contentType(MediaType.APPLICATION_JSON).content(body)).andExpect(status().isOk());
        var preview = target.perform(post(SNAPSHOT + "/preview").header("X-Admin-Token", TOKEN)
                .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isOk())
                .andReturn().getResponse();
        target.perform(post(SNAPSHOT + "/import").header("X-Admin-Token", TOKEN)
                .header(REVISION, preview.getHeader(REVISION)).contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isOk());
    }

    private MockHttpServletResponse firstPage(MockMvc source) throws Exception {
        return source.perform(get(SNAPSHOT + "/page").header("X-Admin-Token", TOKEN))
                .andExpect(status().isOk()).andReturn().getResponse();
    }

    @Test
    void exportsExactly500FlagsInOneImportablePage() throws Exception {
        MockMvc source = server();
        var empty = firstPage(source);
        assertEquals(0, JSON.readTree(empty.getContentAsString()).path("flags").size());
        assertNull(empty.getHeader(NEXT_AFTER));

        importPage(source, batch(0, 500));
        var page = firstPage(source);
        assertEquals(500, JSON.readTree(page.getContentAsString()).path("flags").size());
        assertNull(page.getHeader(NEXT_AFTER));
        assertNotNull(page.getHeader(REVISION));
    }

    @Test
    void restores501FlagsWithoutLosingNamesValuesOrExistingTargetFlags() throws Exception {
        MockMvc source = server();
        MockMvc target = server();
        importPage(source, batch(0, 500));
        importPage(source, batch(500, 501));
        importPage(target, "{\"version\":1,\"flags\":{\"unrelated\":{\"enabled\":false,\"rolloutPercentage\":37}}}");

        var first = firstPage(source);
        var firstBody = JSON.readTree(first.getContentAsString());
        assertEquals(500, firstBody.path("flags").size());
        assertEquals("fixture.499", first.getHeader(NEXT_AFTER));
        assertNotNull(first.getHeader(REVISION));
        var last = source.perform(get(SNAPSHOT + "/page").header("X-Admin-Token", TOKEN)
                .param("after", first.getHeader(NEXT_AFTER))
                .header(REVISION, first.getHeader(REVISION)))
                .andExpect(status().isOk()).andReturn().getResponse();
        var lastBody = JSON.readTree(last.getContentAsString());
        assertEquals(first.getHeader(REVISION), last.getHeader(REVISION));
        assertEquals(1, lastBody.path("flags").size());
        assertTrue(lastBody.path("flags").has("fixture.500"));
        assertNull(last.getHeader(NEXT_AFTER));

        importPage(target, first.getContentAsString());
        importPage(target, last.getContentAsString());
        var restored = JSON.readTree(target.perform(get(SNAPSHOT).header("X-Admin-Token", TOKEN))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).path("flags");
        var original = JSON.readTree(source.perform(get(SNAPSHOT).header("X-Admin-Token", TOKEN))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).path("flags");
        assertEquals(502, restored.size());
        for (int i = 0; i < 501; i++) {
            String name = "fixture.%03d".formatted(i);
            assertTrue(original.has(name), name);
            assertEquals(original.path(name), restored.path(name), name);
        }
        assertFalse(restored.path("unrelated").path("enabled").asBoolean());
        assertEquals(37, restored.path("unrelated").path("rolloutPercentage").asInt());

        target.perform(post(SNAPSHOT + "/import").header("X-Admin-Token", TOKEN)
                .contentType(MediaType.APPLICATION_JSON).content(batch(0, 501)))
                .andExpect(status().isBadRequest());
    }

    @Test
    void continuationRequiresCurrentRevisionAndRejectsMixedCatalogs() throws Exception {
        MockMvc source = server();
        importPage(source, batch(0, 500));
        importPage(source, batch(500, 501));
        var first = firstPage(source);
        source.perform(get(SNAPSHOT + "/page").header("X-Admin-Token", TOKEN)
                .param("after", first.getHeader(NEXT_AFTER)))
                .andExpect(status().isBadRequest());

        importPage(source, batch(501, 502));
        source.perform(get(SNAPSHOT + "/page").header("X-Admin-Token", TOKEN)
                .param("after", first.getHeader(NEXT_AFTER)).header(REVISION, first.getHeader(REVISION)))
                .andExpect(status().isPreconditionFailed());
    }
}
