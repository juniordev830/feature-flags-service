package dev.juniordev.flags;

import java.util.Map;
import java.util.TreeMap;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class RegistryCapacityTest {
    private static final String TOKEN = "synthetic-registry-capacity-test-token";

    @Test
    void fullRegistryRejectsNewNamesAtomicallyButAllowsExistingUpdatesAndDeletion() {
        var controller = new FlagController();
        ReflectionTestUtils.setField(controller, "adminToken", TOKEN);
        for (int start = 0; start < 10_000; start += 500) {
            var batch = new TreeMap<String, FlagController.SnapshotFlag>();
            for (int i = start; i < start + 500; i++)
                batch.put("fixture-" + i, new FlagController.SnapshotFlag(false, 100));
            controller.importSnapshot(TOKEN, new FlagController.SnapshotImportRequest(1, batch));
        }
        assertEquals(10_000, controller.list(TOKEN).size());
        var before = controller.exportSnapshot(TOKEN);
        var audit = controller.auditPage(TOKEN, 0, 100);
        var revision = controller.exportSnapshotPage(TOKEN, null, null).getHeaders().getFirst("X-Snapshot-Revision");
        var request = new FlagController.SnapshotImportRequest(1, Map.of(
                "fixture-0", new FlagController.SnapshotFlag(true, 20),
                "new-flag", new FlagController.SnapshotFlag(true, 100)));
        reject(() -> controller.update("new-flag", TOKEN, new FlagController.UpdateFlag(true)));
        reject(() -> controller.bulkUpdate(TOKEN, Map.of("fixture-0", true, "new-flag", true)));
        reject(() -> controller.previewSnapshot(TOKEN, request));
        reject(() -> controller.compareSnapshot(TOKEN, request));
        reject(() -> controller.importSnapshot(TOKEN, request));
        assertEquals(before, controller.exportSnapshot(TOKEN));
        assertEquals(audit, controller.auditPage(TOKEN, 0, 100));
        assertEquals(revision, controller.exportSnapshotPage(TOKEN, null, null).getHeaders().getFirst("X-Snapshot-Revision"));
        controller.update("fixture-0", TOKEN, new FlagController.UpdateFlag(true));
        controller.delete("fixture-9999", TOKEN);
        controller.importSnapshot(TOKEN, request);
        assertEquals(10_000, controller.list(TOKEN).size());
        assertEquals(20, controller.readRollout("fixture-0", TOKEN).percentage());
        assertTrue(controller.read("new-flag").enabled());
    }

    private static void reject(Runnable action) {
        assertEquals(HttpStatus.CONFLICT, assertThrows(ResponseStatusException.class, action::run).getStatusCode());
    }
}
