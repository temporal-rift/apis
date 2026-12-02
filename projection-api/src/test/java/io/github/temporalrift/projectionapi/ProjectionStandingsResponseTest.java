package io.github.temporalrift.projectionapi;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.dialect.Dialects;

/** Validates concrete projection responses against the bundled response schemas, shared files included. */
class ProjectionStandingsResponseTest {

    private static final String SPECIFICATION = "classpath:openapi/v1/projection.yml#/components/schemas/";
    private static final String GAME_ID = "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11";
    private static final String CALLER = "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10";
    private static final String OTHER = "5e8d2c1b-4a3f-4e7d-8c9b-1a2f3e4d5c6b";

    private static final SchemaRegistry REGISTRY = SchemaRegistry.withDefaultDialect(Dialects.getOpenApi30());

    @Test
    void aPlacementStateCarriesEveryPlayersMatchPointsAndTheVictoryRules() {
        assertValid("PlayerGameStateResponse", state(
                player(CALLER, ", \"matchPoints\": { \"numerator\": 5, \"denominator\": 2 }")
                        + ", " + player(OTHER, ", \"matchPoints\": { \"numerator\": 0, \"denominator\": 1 }"),
                """
                , "victory": { "standingsFormat": "ERA_PLACEMENT", "placementAwards": [ 2, 1 ], "normalVictory": false }"""));
    }

    @Test
    void aTotalRaceStateStaysValid() {
        assertValid("PlayerGameStateResponse", state(player(CALLER, "") + ", " + player(OTHER, ""), ""));
    }

    @Test
    void matchPointsWithoutADenominatorAreInvalid() {
        assertInvalid("PlayerGameStateResponse", state(
                player(CALLER, ", \"matchPoints\": { \"numerator\": 5 }"), ""));
    }

    @Test
    void aBlockedAnnihilateSubmissionIsValid() {
        assertValid("PlayerGameStateResponse", state(player(CALLER, ""), submission("BLOCKED_BY_CHAIN_PROTECTION")));
    }

    @Test
    void anUnknownSubmissionEffectIsInvalid() {
        assertInvalid("PlayerGameStateResponse", state(player(CALLER, ""), submission("DEFLECTED")));
    }

    @Test
    void aHistoryEraCarriesOneStandingPerSeat() {
        assertValid("GameHistoryResponse", history("""
                , "standings": [
                    { "playerId": "%s", "eraScore": 6, "eraAward": { "numerator": 2, "denominator": 1 } },
                    { "playerId": "%s", "eraScore": 0, "eraAward": { "numerator": 0, "denominator": 1 } } ]"""
                .formatted(CALLER, OTHER)));
    }

    @Test
    void aHistoryStandingWithoutAnAwardIsInvalid() {
        assertInvalid("GameHistoryResponse", history("""
                , "standings": [ { "playerId": "%s", "eraScore": 6 } ]""".formatted(CALLER)));
    }

    @Test
    void finalScoresCarryMatchPointsUnderPlacement() {
        assertValid("FinalScore", """
                { "playerId": "%s", "score": 14, "matchPoints": { "numerator": 7, "denominator": 2 } }"""
                .formatted(CALLER));
    }

    private static String state(String players, String extra) {
        return """
                { "gameId": "%s", "eraNumber": 2, "phase": "ACTION_ROUND_2", "myHand": [], "myScore": 9,
                  "myRevealedIntel": [], "activeEvents": [], "players": [ %s ], "winScoreThreshold": 20%s }"""
                .formatted(GAME_ID, players, extra);
    }

    private static String player(String playerId, String matchPoints) {
        return "{ \"playerId\": \"%s\", \"score\": 9, \"isConnected\": true%s }".formatted(playerId, matchPoints);
    }

    private static String submission(String effect) {
        return """
                , "mySubmissions": [ { "eraNumber": 2, "roundNumber": 1, "window": "ACTION", "status": "ACCEPTED",
                                       "choice": "SPECIAL", "specialAction": "ANNIHILATE", "effect": "%s" } ]"""
                .formatted(effect);
    }

    private static String history(String standings) {
        return """
                { "gameId": "%s", "eras": [ { "eraNumber": 1, "outcomes": [], "paradoxesCascaded": 0,
                                               "myHand": []%s } ] }"""
                .formatted(GAME_ID, standings);
    }

    private static void assertValid(String component, String body) {
        var errors = schema(component).validate(body, InputFormat.JSON);
        assertTrue(errors.isEmpty(), () -> component + " rejected a valid body: " + errors);
    }

    private static void assertInvalid(String component, String body) {
        assertFalse(schema(component).validate(body, InputFormat.JSON).isEmpty(),
                () -> component + " accepted an invalid body: " + body);
    }

    private static Schema schema(String component) {
        return REGISTRY.getSchema(SchemaLocation.of(SPECIFICATION + component));
    }
}
