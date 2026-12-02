package io.github.temporalrift.timelineevent;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;

/** Validates concrete timeline payloads against the bundled message schemas. */
class TimelineEventPayloadTest {

    private static final String SPECIFICATION = "classpath:asyncapi/asyncapi.yml#/components/schemas/";
    private static final String ROUND = """
            "gameId": "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11", "eraNumber": 2, "roundNumber": 1,
            "targetEventId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44",
            "targetOutcomeId": "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10\"""";
    private static final String CHAIN = """
            "gameId": "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11", "eraNumber": 2,
            "chainId": "7b1e4d3c-2f5a-4c8e-9d6b-3a2f1e0c9b87", "playerId": "5e8d2c1b-4a3f-4e7d-8c9b-1a2f3e4d5c6b\"""";

    private static final SchemaRegistry REGISTRY = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_7);

    @Test
    void aMimicThatCopiedNothingIsValid() {
        assertValid("MimicCopyResolvedPayload", mimic("\"copied\": false, \"tookEffect\": false"));
    }

    @Test
    void aMimicWithoutItsEffectFlagIsInvalid() {
        assertInvalid("MimicCopyResolvedPayload", mimic("\"copied\": true"));
    }

    @Test
    void aMimicNamesNoCopiedPlayerOrCard() {
        var properties = REGISTRY.getSchema(SchemaLocation.of(SPECIFICATION + "MimicCopyResolvedPayload"))
                .getSchemaNode()
                .get("properties")
                .fieldNames();
        var names = new HashSet<String>();
        properties.forEachRemaining(names::add);

        assertTrue(Set.of("gameId", "eraNumber", "roundNumber", "mimickingPlayerId", "targetEventId",
                        "targetOutcomeId", "copied", "tookEffect")
                .containsAll(names), () -> "unexpected Mimic property among " + names);
    }

    @Test
    void aBlockedAnnihilateIsValid() {
        assertValid("AnnihilationResolvedPayload", annihilation(", \"blockedByChainProtection\": true"));
    }

    @Test
    void anAnnihilateFromAnOlderProducerStaysValid() {
        assertValid("AnnihilationResolvedPayload", annihilation(""));
    }

    @Test
    void aLinkClearedByAnAnnihilationWithoutChainConflictIsValid() {
        assertValid("ChainLinkInvalidatedPayload", invalidation("OUTCOME_ANNIHILATED"));
    }

    @Test
    void anUnknownClearCauseIsInvalid() {
        assertInvalid("ChainLinkInvalidatedPayload", invalidation("LINK_ERASED"));
    }

    @Test
    void aConsumedProtectionKeepsItsShape() {
        assertValid("ChainProtectionConsumedPayload", """
                { %s, "protectedEventId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44",
                  "protectedOutcomeId": "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10" }""".formatted(CHAIN));
    }

    private static String mimic(String result) {
        return "{ %s, \"mimickingPlayerId\": \"5e8d2c1b-4a3f-4e7d-8c9b-1a2f3e4d5c6b\", %s }".formatted(ROUND, result);
    }

    private static String annihilation(String blocked) {
        return """
                { %s, "annihilatingPlayerId": "5e8d2c1b-4a3f-4e7d-8c9b-1a2f3e4d5c6b", "erased": false,
                  "wasLeading": true%s }""".formatted(ROUND, blocked);
    }

    private static String invalidation(String cause) {
        return """
                { %s, "invalidatedEventId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44",
                  "invalidatedOutcomeId": "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10", "chainLength": 2,
                  "cause": "%s" }""".formatted(CHAIN, cause);
    }

    private static void assertValid(String component, String payload) {
        var errors = schema(component).validate(payload, InputFormat.JSON);
        assertTrue(errors.isEmpty(), () -> component + " rejected a valid payload: " + errors);
    }

    private static void assertInvalid(String component, String payload) {
        assertFalse(schema(component).validate(payload, InputFormat.JSON).isEmpty(),
                () -> component + " accepted an invalid payload: " + payload);
    }

    private static Schema schema(String component) {
        return REGISTRY.getSchema(SchemaLocation.of(SPECIFICATION + component));
    }
}
