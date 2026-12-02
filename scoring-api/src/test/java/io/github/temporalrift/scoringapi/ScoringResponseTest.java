package io.github.temporalrift.scoringapi;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.dialect.Dialects;

/** Validates concrete scoring responses against the bundled response schemas, shared files included. */
class ScoringResponseTest {

    private static final String SPECIFICATION = "classpath:openapi/v1/scoring.yml#/components/schemas/";
    private static final String GAME_ID = "6f3f2a52-4f0a-4c69-9a39-2a8f0e2b9d11";
    private static final String PLAYER = "1d4c7b2e-9a3f-4e1b-8c6d-5f2a7e9b3c10";

    private static final SchemaRegistry REGISTRY = SchemaRegistry.withDefaultDialect(Dialects.getOpenApi30());

    @Test
    void scoresCarryExactMatchPoints() {
        assertValid("ScoresResponse", scores(", \"matchPoints\": { \"numerator\": 7, \"denominator\": 12 }"));
    }

    @Test
    void scoresWithoutMatchPointsStayValid() {
        assertValid("ScoresResponse", scores(""));
    }

    @Test
    void negativeMatchPointsAreInvalid() {
        assertInvalid("ScoresResponse", scores(", \"matchPoints\": { \"numerator\": -7, \"denominator\": 12 }"));
    }

    @Test
    void aHistoryCarriesStandingsAndASuppressedDelta() {
        assertValid("ScoresHistoryResponse", history("""
                , "standings": [ { "playerId": "%s", "eraScore": 3,
                                   "eraAward": { "numerator": 1, "denominator": 2 },
                                   "matchPoints": { "numerator": 5, "denominator": 2 } } ]""".formatted(PLAYER)));
    }

    @Test
    void aHistoryStandingWithoutCumulativeMatchPointsIsInvalid() {
        assertInvalid("ScoresHistoryResponse", history("""
                , "standings": [ { "playerId": "%s", "eraScore": 3,
                                   "eraAward": { "numerator": 1, "denominator": 2 } } ]""".formatted(PLAYER)));
    }

    private static String scores(String matchPoints) {
        return """
                { "gameId": "%s", "eraNumber": 2,
                  "scores": [ { "playerId": "%s", "playerName": "Ada", "score": 9%s } ] }"""
                .formatted(GAME_ID, PLAYER, matchPoints);
    }

    private static String history(String standings) {
        return """
                { "gameId": "%s", "history": [ { "eraNumber": 1, "deltas": [
                    { "playerId": "%s", "pointsDelta": 0, "reason": "CORRUPTED_OPPONENT_CARD",
                      "suppressedBy": "ANNIHILATED_OUTCOME" } ]%s } ] }"""
                .formatted(GAME_ID, PLAYER, standings);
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
