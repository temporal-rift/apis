package io.github.temporalrift.scoringevent;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;

/** Validates concrete scoring payloads against the bundled message schemas, shared files included. */
class ScoringEventPayloadTest {

    private static final String SPECIFICATION = "classpath:asyncapi/asyncapi.yml#/components/schemas/";
    private static final String GAME_ID = "\"gameId\": \"6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11\"";

    private static final SchemaRegistry REGISTRY = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_7);

    @Test
    void aSharedPlaceIsCarriedExactly() {
        assertValid("EraStandingsUpdatedPayload", standings(
                standing(6, true, fraction(2, 1), fraction(2, 1)),
                standing(3, true, fraction(1, 2), fraction(1, 2)),
                standing(3, true, fraction(1, 2), fraction(1, 2)),
                standing(0, false, fraction(0, 1), fraction(0, 1))));
    }

    @Test
    void aStandingWithoutAnAwardIsInvalid() {
        assertInvalid("EraStandingsUpdatedPayload", standings("""
                { "playerId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44", "eraScore": 6, "eligible": true,
                  "matchPoints": { "numerator": 2, "denominator": 1 } }"""));
    }

    @Test
    void aZeroDenominatorIsInvalid() {
        assertInvalid("EraStandingsUpdatedPayload", standings(
                standing(6, true, fraction(1, 0), fraction(2, 1))));
    }

    @Test
    void aNegativeNumeratorIsInvalid() {
        assertInvalid("EraStandingsUpdatedPayload", standings(
                standing(6, true, fraction(-1, 2), fraction(2, 1))));
    }

    @Test
    void anEraBeforeTheFirstIsInvalid() {
        assertInvalid("EraStandingsUpdatedPayload", "{ " + GAME_ID + ", \"eraNumber\": 0, \"standings\": [] }");
    }

    @Test
    void aSuppressedCorruptEntryNamesTheReasonCreditedInstead() {
        assertValid("ScoreUpdate", update(
                "\"reason\": \"CORRUPTED_OPPONENT_CARD\", \"pointsDelta\": 0, \"suppressedBy\": \"ANNIHILATED_OUTCOME\""));
    }

    @Test
    void anEntryFromAnOlderProducerStaysValid() {
        assertValid("ScoreUpdate", update("\"reason\": \"ANNIHILATED_OUTCOME\", \"pointsDelta\": 3"));
    }

    @Test
    void aVoidPaymentEntryIsValid() {
        assertValid("ScoreUpdate", update("\"reason\": \"DECLARED_OUTCOME_VOIDED\", \"pointsDelta\": 1"));
    }

    private static String standings(String... entries) {
        return "{ " + GAME_ID + ", \"eraNumber\": 1, \"standings\": [ " + String.join(", ", entries) + " ] }";
    }

    private static String standing(int eraScore, boolean eligible, String eraAward, String matchPoints) {
        return """
                { "playerId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44", "eraScore": %d, "eligible": %b,
                  "eraAward": %s, "matchPoints": %s }"""
                .formatted(eraScore, eligible, eraAward, matchPoints);
    }

    private static String fraction(int numerator, int denominator) {
        return "{ \"numerator\": %d, \"denominator\": %d }".formatted(numerator, denominator);
    }

    private static String update(String fields) {
        return """
                { "playerId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44", "faction": "ERASERS", %s, "newTotal": 7 }"""
                .formatted(fields);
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
