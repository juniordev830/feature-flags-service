package dev.juniordev.flags;

import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FlagAtomicityTest {
    private static final String TOKEN = "local-junit-fixture-token-000000000";

    @Test
    void readersOnlySeeCompleteBulkUpdates() throws Exception {
        verifyConcurrentReads(false);
    }

    @Test
    void readersOnlySeeCompleteSnapshotImports() throws Exception {
        verifyConcurrentReads(true);
    }

    private void verifyConcurrentReads(boolean importSnapshot) throws Exception {
        var controller = new FlagController();
        ReflectionTestUtils.setField(controller, "adminToken", TOKEN);
        var names = IntStream.range(0, 60).mapToObj(i -> "sample-" + i).toList();
        var allOn = new TreeMap<String, Boolean>();
        var allOff = new TreeMap<String, Boolean>();
        var snapshotOn = new TreeMap<String, FlagController.SnapshotFlag>();
        var snapshotOff = new TreeMap<String, FlagController.SnapshotFlag>();
        names.forEach(name -> {
            allOn.put(name, true);
            allOff.put(name, false);
            snapshotOn.put(name, new FlagController.SnapshotFlag(true, 100));
            snapshotOff.put(name, new FlagController.SnapshotFlag(false, 100));
        });
        var importOn = new FlagController.SnapshotImportRequest(1, snapshotOn);
        var importOff = new FlagController.SnapshotImportRequest(1, snapshotOff);
        controller.bulkUpdate(TOKEN, allOff);

        var batch = new FlagController.BatchEvaluationRequest("synthetic-reader", names);
        var matrix = new FlagController.MatrixEvaluationRequest(
                java.util.List.of("first-fixture", "second-fixture"), names);
        var executor = Executors.newFixedThreadPool(2);
        var start = new CountDownLatch(1);
        try {
            var writes = executor.submit(() -> {
                start.await();
                for (int i = 0; i < 300; i++) {
                    if (importSnapshot) {
                        controller.importSnapshot(TOKEN, importOn);
                        controller.importSnapshot(TOKEN, importOff);
                    } else {
                        controller.bulkUpdate(TOKEN, allOn);
                        controller.bulkUpdate(TOKEN, allOff);
                    }
                }
                return null;
            });
            var reads = executor.submit(() -> {
                start.await();
                for (int i = 0; i < 300; i++) {
                    verifyUniform(controller.list(TOKEN));
                    var snapshot = controller.exportSnapshot(TOKEN).flags();
                    assertEquals(60, snapshot.size());
                    assertEquals(1, snapshot.values().stream().map(
                            FlagController.SnapshotFlag::enabled).distinct().count());
                    verifyUniform(controller.evaluateBatch(batch));
                    var decisions = controller.evaluateMatrix(matrix);
                    assertEquals(2, decisions.size());
                    decisions.values().forEach(FlagAtomicityTest::verifyUniform);
                    assertEquals(decisions.get("first-fixture"), decisions.get("second-fixture"));
                }
                return null;
            });
            start.countDown();
            reads.get(15, TimeUnit.SECONDS);
            writes.get(15, TimeUnit.SECONDS);
        } finally {
            executor.shutdownNow();
        }
    }

    private static void verifyUniform(Map<String, Boolean> values) {
        assertEquals(60, values.size());
        assertEquals(1, values.values().stream().distinct().count(),
                "a leitura não pode misturar duas configurações");
    }
}
