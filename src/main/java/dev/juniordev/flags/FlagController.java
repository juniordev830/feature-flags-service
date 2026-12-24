package dev.juniordev.flags;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Collection;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/flags")
public class FlagController {
    private static final Pattern NAME = Pattern.compile("[a-z][a-z0-9._-]{0,63}");
    private record Configuration(boolean enabled, int rolloutPercentage) {}
    // Endpoints that read or mutate the registry or its audit journal share this monitor.
    // Releasing it publishes a complete update and its event as one in-memory operation.
    private final NavigableMap<String, Configuration> flags = new TreeMap<>();
    private final FlagAuditLog audit = new FlagAuditLog();
    private static final int MAX_SNAPSHOT_FLAGS = 500;
    private static final int MAX_REGISTRY_FLAGS = 10_000;
    private static final String SNAPSHOT_NEXT_AFTER_HEADER = "X-Snapshot-Next-After";
    private static final String SNAPSHOT_REVISION_HEADER = "X-Snapshot-Revision";
    private String snapshotRevision = UUID.randomUUID().toString();

    private void recordMutation(String operation, Collection<String> names) {
        audit.record(operation, names);
        snapshotRevision = UUID.randomUUID().toString();
    }
    @Value("${feature.flags.admin-token:}") private String adminToken;

    /** Called while holding the registry monitor, before any mutation. */
    private void requireCapacity(Collection<String> names) {
        long added = names.stream().filter(name -> !flags.containsKey(name)).count();
        if (added > MAX_REGISTRY_FLAGS - flags.size())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Registry capacity reached");
    }

    private void validateName(String name) {
        if (!NAME.matcher(name).matches())
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid flag name");
    }

    private void requireAdminToken(String supplied) {
        if (adminToken.length() < 32)
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Configure 32+ character admin token");
        if (supplied == null ||
                !MessageDigest.isEqual(adminToken.getBytes(StandardCharsets.UTF_8),
                                       supplied.getBytes(StandardCharsets.UTF_8)))
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Unauthorized");
    }

    public record FlagValue(String name, boolean enabled) {}
    public record UpdateFlag(Boolean enabled) {}
    public record UpdateRollout(Integer percentage) {}
    public record RolloutValue(String name, int percentage) {}

    @GetMapping("/{name}")
    public synchronized FlagValue read(@PathVariable String name) {
        validateName(name);
        Configuration config = flags.get(name);
        return new FlagValue(name, config != null && config.enabled());
    }

    /** Only explicitly configured flags are listed; unknown flags default to false. */
    @GetMapping
    public synchronized Map<String, Boolean> list(@RequestHeader(value = "X-Admin-Token", required = false) String supplied) {
        requireAdminToken(supplied);
        var listed = new TreeMap<String, Boolean>();
        flags.forEach((name, config) -> listed.put(name, config.enabled()));
        return listed;
    }

    /**
     * Applies a validated batch so a deployment can update several flags in one request.
     * Validation runs before the map is changed, preventing partial writes.
     */
    @PostMapping("/bulk")
    public synchronized Map<String, Boolean> bulkUpdate(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody Map<String, Boolean> updates) {
        requireAdminToken(supplied);
        if (updates == null || updates.isEmpty() || updates.size() > 100)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provide 1..100 flags");
        var validated = new TreeMap<String, Boolean>();
        updates.forEach((name, enabled) -> {
            if (name == null || !NAME.matcher(name).matches() || enabled == null)
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid bulk flag update");
            validated.put(name, enabled);
        });
        requireCapacity(validated.keySet());
        validated.forEach((name, enabled) -> flags.compute(name,
                (key, existing) -> new Configuration(enabled, existing == null ? 100 : existing.rolloutPercentage())));
        recordMutation("bulk-update", validated.keySet());
        return validated;
    }

    @PutMapping("/{name}")
    public synchronized FlagValue update(@PathVariable String name,
                            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
                            @RequestBody UpdateFlag update) {
        validateName(name);
        requireAdminToken(supplied);
        if (update == null || update.enabled() == null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "enabled required");
        requireCapacity(java.util.List.of(name));
        flags.compute(name, (key, existing) -> new Configuration(
                update.enabled(), existing == null ? 100 : existing.rolloutPercentage()));
        recordMutation("update", java.util.List.of(name));
        return new FlagValue(name, update.enabled());
    }

    /**
     * Evaluates a percentage rollout consistently for the same flag/subject pair.
     * Rollouts are release controls, NOT authentication or authorization.
     */
    @GetMapping("/{name}/evaluate")
    public synchronized FlagValue evaluate(@PathVariable String name, @RequestParam String subject) {
        validateName(name);
        if (subject.isBlank() || subject.length() > 256)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "subject must contain 1..256 characters");
        Configuration config = flags.get(name);
        boolean enabled = config != null && config.enabled() &&
                RolloutPolicy.includes(name, subject, config.rolloutPercentage());
        return new FlagValue(name, enabled);
    }

    /**
     * Evaluate a single subject against multiple flags in one network request.
     * No configured-flag inventory is exposed: only requested names are returned.
     * Invalid requests are rejected before evaluating any flag.
     */
    public record BatchEvaluationRequest(String subject, java.util.List<String> names) {}

    @PostMapping("/evaluate")
    public synchronized Map<String, Boolean> evaluateBatch(@RequestBody BatchEvaluationRequest request) {
        if (request == null || request.subject() == null ||
                request.subject().isBlank() || request.subject().length() > 256)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "subject must contain 1..256 characters");
        if (request.names() == null || request.names().isEmpty() || request.names().size() > 100)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provide 1..100 flag names");
        var names = new java.util.TreeSet<String>();
        for (String name : request.names()) {
            if (name == null || !NAME.matcher(name).matches() || !names.add(name))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid or duplicate flag name");
        }
        var result = new TreeMap<String, Boolean>();
        for (String name : names) {
            Configuration config = flags.get(name);
            result.put(name, config != null && config.enabled() &&
                    RolloutPolicy.includes(name, request.subject(), config.rolloutPercentage()));
        }
        return result;
    }


    /**
     * Bounded matrix evaluation supports comparing rollout decisions across
     * a cohort of subjects without exposing the complete flag inventory.
     * Both dimensions are validated before any result is calculated.
     */
    public record MatrixEvaluationRequest(
            java.util.List<String> subjects, java.util.List<String> names) {}

    @PostMapping("/evaluate/matrix")
    public synchronized Map<String, Map<String, Boolean>> evaluateMatrix(
            @RequestBody MatrixEvaluationRequest request) {
        if (request == null || request.subjects() == null || request.names() == null ||
                request.subjects().isEmpty() || request.names().isEmpty() ||
                request.subjects().size() > 50 || request.names().size() > 100 ||
                (long) request.subjects().size() * request.names().size() > 1_000)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Provide 1..50 subjects, 1..100 flags, max 1000 evaluations");
        var subjects = new java.util.TreeSet<String>();
        for (String subject : request.subjects()) {
            if (subject == null || subject.isBlank() || subject.length() > 256 ||
                    !subjects.add(subject))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Invalid or duplicate subject");
        }
        var names = new java.util.TreeSet<String>();
        for (String name : request.names()) {
            if (name == null || !NAME.matcher(name).matches() || !names.add(name))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Invalid or duplicate flag name");
        }
        var result = new TreeMap<String, Map<String, Boolean>>();
        for (String subject : subjects) {
            var decisions = new TreeMap<String, Boolean>();
            for (String name : names) {
                Configuration config = flags.get(name);
                decisions.put(name, config != null && config.enabled() &&
                        RolloutPolicy.includes(name, subject, config.rolloutPercentage()));
            }
            result.put(subject, decisions);
        }
        return result;
    }

    @GetMapping("/{name}/rollout")
    public synchronized RolloutValue readRollout(
            @PathVariable String name,
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied) {
        validateName(name);
        requireAdminToken(supplied);
        Configuration config = flags.get(name);
        if (config == null)
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Flag is not configured");
        return new RolloutValue(name, config.rolloutPercentage());
    }

    /** A rollout is configured only after the flag has been explicitly created. */
    @PutMapping("/{name}/rollout")
    public synchronized RolloutValue updateRollout(
            @PathVariable String name,
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody UpdateRollout update) {
        validateName(name);
        requireAdminToken(supplied);
        if (update == null || update.percentage() == null ||
                update.percentage() < 0 || update.percentage() > 100)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "percentage must be 0..100");
        Configuration config = flags.computeIfPresent(name,
                (key, existing) -> new Configuration(existing.enabled(), update.percentage()));
        if (config == null)
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Flag is not configured");
        recordMutation("rollout-update", java.util.List.of(name));
        return new RolloutValue(name, config.rolloutPercentage());
    }


    /**
     * Versioned snapshots support backups and controlled promotion between environments.
     * The export includes only explicitly configured flags and requires admin access.
     * Import is a merge: flags not present in the snapshot remain unchanged.
     */
    public record SnapshotFlag(Boolean enabled, Integer rolloutPercentage) {}
    public record SnapshotImportRequest(Integer version, Map<String, SnapshotFlag> flags) {}
    public record SnapshotExport(int version, Map<String, SnapshotFlag> flags) {}
    public record SnapshotImportResult(int version, int imported, java.util.List<String> names) {}

    @GetMapping("/snapshot")
    public synchronized SnapshotExport exportSnapshot(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied) {
        requireAdminToken(supplied);
        var result = new TreeMap<String, SnapshotFlag>();
        flags.forEach((name, config) ->
                result.put(name, new SnapshotFlag(config.enabled(), config.rolloutPercentage())));
        return new SnapshotExport(1, result);
    }

    /** Export one directly importable part from a consistent source revision. */
    @GetMapping("/snapshot/page")
    public synchronized ResponseEntity<SnapshotExport> exportSnapshotPage(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestHeader(value = SNAPSHOT_REVISION_HEADER, required = false) String expectedRevision,
            @RequestParam(name = "after", required = false) String after) {
        requireAdminToken(supplied);
        if (after != null) {
            validateName(after);
            if (expectedRevision == null || expectedRevision.isBlank())
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Snapshot revision is required to continue");
        }
        if (expectedRevision != null && !snapshotRevision.equals(expectedRevision))
            throw new ResponseStatusException(HttpStatus.PRECONDITION_FAILED, "Snapshot export is stale");

        var remaining = (after == null ? flags : flags.tailMap(after, false)).entrySet().iterator();
        var page = new TreeMap<String, SnapshotFlag>();
        while (page.size() < MAX_SNAPSHOT_FLAGS && remaining.hasNext()) {
            var entry = remaining.next();
            var config = entry.getValue();
            page.put(entry.getKey(), new SnapshotFlag(config.enabled(), config.rolloutPercentage()));
        }
        var response = ResponseEntity.ok().header(SNAPSHOT_REVISION_HEADER, snapshotRevision);
        if (remaining.hasNext())
            response.header(SNAPSHOT_NEXT_AFTER_HEADER, page.lastKey());
        return response.body(new SnapshotExport(1, page));
    }

    /**
     * Validate the complete snapshot before modifying any configuration.
     * A maximum of 500 flags prevents accidental unbounded administrative imports.
     */
    private TreeMap<String, Configuration> validateSnapshot(SnapshotImportRequest request) {
        if (request == null || request.version() == null || request.version() != 1)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unsupported snapshot version");
        if (request.flags() == null || request.flags().size() > MAX_SNAPSHOT_FLAGS)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provide a snapshot flags object with at most " + MAX_SNAPSHOT_FLAGS + " entries");
        var validated = new TreeMap<String, Configuration>();
        request.flags().forEach((name, value) -> {
            if (name == null || !NAME.matcher(name).matches() ||
                    value == null || value.enabled() == null ||
                    value.rolloutPercentage() == null ||
                    value.rolloutPercentage() < 0 || value.rolloutPercentage() > 100)
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid snapshot flag");
            validated.put(name, new Configuration(value.enabled(), value.rolloutPercentage()));
        });
        return validated;
    }

    /**
     * Dry-run an import using exactly the same validation as the real import.
     * The response lists the names that would be updated, without changing state.
     */
    @PostMapping("/snapshot/validate")
    public synchronized SnapshotImportResult previewSnapshot(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody SnapshotImportRequest request) {
        requireAdminToken(supplied);
        var validated = validateSnapshot(request);
        requireCapacity(validated.keySet());
        return new SnapshotImportResult(1, validated.size(), java.util.List.copyOf(validated.keySet()));
    }

    public record SnapshotChange(String name, String action, SnapshotFlag before, SnapshotFlag after) {}
    public record SnapshotSummary(long created, long updated, long unchanged) {}
    public record SnapshotPreview(int version, java.util.List<SnapshotChange> changes, SnapshotSummary summary) {}

    /** Compare only the requested names against one consistent in-memory state. */
    @PostMapping("/snapshot/preview")
    public synchronized ResponseEntity<SnapshotPreview> compareSnapshotHttp(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody SnapshotImportRequest request) {
        SnapshotPreview preview = compareSnapshot(supplied, request);
        return ResponseEntity.ok().header(SNAPSHOT_REVISION_HEADER, snapshotRevision).body(preview);
    }

    public synchronized SnapshotPreview compareSnapshot(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody SnapshotImportRequest request) {
        requireAdminToken(supplied);
        var validated = validateSnapshot(request);
        requireCapacity(validated.keySet());
        var changes = validated.entrySet().stream().map(entry -> {
            Configuration proposed = entry.getValue();
            Configuration current = flags.get(entry.getKey());
            String action = current == null ? "create" : current.equals(proposed) ? "unchanged" : "update";
            SnapshotFlag before = current == null ? null :
                    new SnapshotFlag(current.enabled(), current.rolloutPercentage());
            return new SnapshotChange(entry.getKey(), action, before,
                    new SnapshotFlag(proposed.enabled(), proposed.rolloutPercentage()));
        }).toList();
        long created = changes.stream().filter(change -> "create".equals(change.action())).count();
        long updated = changes.stream().filter(change -> "update".equals(change.action())).count();
        return new SnapshotPreview(1, changes,
                new SnapshotSummary(created, updated, changes.size() - created - updated));
    }

    /**
     * Merge a validated snapshot. Readers see only the complete state before or
     * after the merge in this process.
     */
    public synchronized SnapshotImportResult importSnapshot(String supplied, SnapshotImportRequest request) {
        return importSnapshotHttp(supplied, request, null);
    }

    @PostMapping("/snapshot/import")
    public synchronized SnapshotImportResult importSnapshotHttp(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestBody SnapshotImportRequest request,
            @RequestHeader(value = SNAPSHOT_REVISION_HEADER, required = false) String expectedRevision) {
        requireAdminToken(supplied);
        if (expectedRevision != null && !snapshotRevision.equals(expectedRevision))
            throw new ResponseStatusException(HttpStatus.PRECONDITION_FAILED, "Snapshot preview is stale");
        var validated = validateSnapshot(request);
        requireCapacity(validated.keySet());
        if (!validated.isEmpty()) {
            flags.putAll(validated);
            recordMutation("snapshot-import", validated.keySet());
        }
        return new SnapshotImportResult(1, validated.size(), java.util.List.copyOf(validated.keySet()));
    }

    /**
     * Administrative audit history is cursor-paginated and bounded in memory.
     * No request body, token or evaluation subject is retained in the journal.
     */
    @GetMapping("/audit")
    public synchronized FlagAuditLog.Page auditPage(
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied,
            @RequestParam(defaultValue = "0") long after,
            @RequestParam(defaultValue = "50") int limit) {
        requireAdminToken(supplied);
        if (after < 0 || limit < 1 || limit > FlagAuditLog.MAX_PAGE_SIZE)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid audit pagination");
        return audit.page(after, limit);
    }

    @GetMapping("/audit/{id}")
    public synchronized FlagAuditLog.Event auditEvent(
            @PathVariable long id,
            @RequestHeader(value = "X-Admin-Token", required = false) String supplied) {
        requireAdminToken(supplied);
        return audit.find(id).orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND, "Audit event not found"));
    }

    /** Removing a flag restores its default disabled state. */
    @DeleteMapping("/{name}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public synchronized void delete(@PathVariable String name,
                       @RequestHeader(value = "X-Admin-Token", required = false) String supplied) {
        validateName(name);
        requireAdminToken(supplied);
        if (flags.remove(name) != null)
            recordMutation("delete", java.util.List.of(name));
    }
}
