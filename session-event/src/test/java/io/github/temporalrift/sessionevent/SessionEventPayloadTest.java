package io.github.temporalrift.sessionevent;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;

/** Validates concrete session payloads against the bundled message schemas, shared files included. */
class SessionEventPayloadTest {

    private static final String SPECIFICATION = "classpath:asyncapi/asyncapi.yml#/components/schemas/";

    private static final SchemaRegistry REGISTRY = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_7);

    @Test
    void aStartFactFromAnOlderProducerStaysValid() {
        assertValid("GameStartedPayload", gameStarted(""));
    }

    @Test
    void aPlacementStartFactIsValid() {
        assertValid("GameStartedPayload", gameStarted("""
                , "victory": { "standingsFormat": "ERA_PLACEMENT", "placementAwards": [ 2, 1 ], "normalVictory": false }"""));
    }

    @Test
    void todaysRaceIsValid() {
        assertValid("GameStartedPayload", gameStarted("""
                , "victory": { "standingsFormat": "TOTAL", "normalVictory": true, "winScoreThreshold": 20 }"""));
    }

    @Test
    void anUnknownStandingsFormatIsInvalid() {
        assertInvalid("GameStartedPayload", gameStarted("""
                , "victory": { "standingsFormat": "LEAGUE", "normalVictory": false }"""));
    }

    @Test
    void victoryRulesWithoutTheirFormatAreInvalid() {
        assertInvalid("GameStartedPayload", gameStarted(", \"victory\": { \"normalVictory\": true }"));
    }

    @Test
    void finalScoresCarryMatchPointsUnderPlacement() {
        assertValid("GameEndedPayload", gameEnded(", \"matchPoints\": { \"numerator\": 5, \"denominator\": 2 }"));
    }

    @Test
    void finalScoresWithoutMatchPointsStayValid() {
        assertValid("GameEndedPayload", gameEnded(""));
    }

    @Test
    void finalMatchPointsWithAZeroDenominatorAreInvalid() {
        assertInvalid("GameEndedPayload", gameEnded(", \"matchPoints\": { \"numerator\": 5, \"denominator\": 0 }"));
    }

    private static String gameStarted(String victory) {
        return """
                { "gameId": "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11", "lobbyId": "0c2b8f1e-7d3a-4e55-8b8e-1f7a9c3d2e44",
                  "players": [ { "playerId": "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10", "playerName": "Ada" } ],
                  "totalFactions": 5, "deckSize": 30, "winScoreThreshold": 20%s }"""
                .formatted(victory);
    }

    private static String gameEnded(String matchPoints) {
        return """
                { "gameId": "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11", "endReason": "TIMELINE_STABILIZED",
                  "finalScores": [ { "playerId": "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10", "faction": "WEAVERS",
                                     "score": 14%s } ] }"""
                .formatted(matchPoints);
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
