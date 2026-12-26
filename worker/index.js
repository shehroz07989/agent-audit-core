const ALLOWED_FIELDS = new Set([
  "request_id",
  "payload_hash",
  "prev_hash",
  "claimed_count",
  "actual_count",
  "verdict",
]);

const ALLOWED_VERDICTS = new Set([
  "VERIFIED",
  "CONFIRMED_FAILURE",
  "PHANTOM_CLAIM",
  "UNEXPECTED_WRITE",
]);

const ASSERT_FIELDS = new Set([
  "request_id",
  "claimed_status",
  "actual_records",
]);

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function validateEvent(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return "Request body must be a JSON object.";
  }

  for (const key of Object.keys(body)) {
    if (!ALLOWED_FIELDS.has(key)) {
      return `Forbidden or unknown field: ${key}`;
    }
  }

  for (const field of ALLOWED_FIELDS) {
    if (!(field in body)) {
      return `Missing required field: ${field}`;
    }
  }

  if (typeof body.request_id !== "string" || body.request_id.trim() === "") {
    return "request_id must be a non-empty string.";
  }
  if (typeof body.payload_hash !== "string" || body.payload_hash.trim() === "") {
    return "payload_hash must be a non-empty string.";
  }
  if (body.prev_hash !== null && typeof body.prev_hash !== "string") {
    return "prev_hash must be a string or null.";
  }
  if (!Number.isInteger(body.claimed_count) || body.claimed_count < 0) {
    return "claimed_count must be an integer >= 0.";
  }
  if (!Number.isInteger(body.actual_count) || body.actual_count < 0) {
    return "actual_count must be an integer >= 0.";
  }
  if (!ALLOWED_VERDICTS.has(body.verdict)) {
    return "verdict must be VERIFIED, CONFIRMED_FAILURE, PHANTOM_CLAIM, or UNEXPECTED_WRITE.";
  }

  return null;
}

function validateAssertBody(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return "Request body must be a JSON object.";
  }
  for (const key of Object.keys(body)) {
    if (!ASSERT_FIELDS.has(key)) {
      return `Forbidden or unknown field: ${key}`;
    }
  }
  for (const field of ASSERT_FIELDS) {
    if (!(field in body)) {
      return `Missing required field: ${field}`;
    }
  }
  if (typeof body.request_id !== "string" || body.request_id.trim() === "") {
    return "request_id must be a non-empty string.";
  }
  if (body.claimed_status !== "SUCCESS" && body.claimed_status !== "FAILED") {
    return "claimed_status must be SUCCESS or FAILED.";
  }
  if (!Number.isInteger(body.actual_records) || body.actual_records < 0) {
    return "actual_records must be an integer >= 0.";
  }
  return null;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/v1/events/ingest") {
      if (request.method !== "POST") {
        return jsonResponse({ ok: false, error: "Method not allowed. Use POST." }, 405);
      }

      if (!env.INGEST_API_KEY) {
        return jsonResponse({ ok: false, error: "Server API key is not configured." }, 500);
      }
      const apiKey = request.headers.get("X-API-Key");
      if (!apiKey || apiKey !== env.INGEST_API_KEY) {
        return jsonResponse({ ok: false, error: "Unauthorized: invalid or missing API key." }, 401);
      }

      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error: "Invalid JSON body." }, 400);
      }

      const validationError = validateEvent(body);
      if (validationError !== null) {
        return jsonResponse({ ok: false, error: validationError }, 400);
      }

      let result;
      try {
        result = await env.DB.prepare(
          `INSERT INTO audit_events
           (request_id, payload_hash, prev_hash, claimed_count, actual_count, verdict)
           VALUES (?, ?, ?, ?, ?, ?)`
        )
          .bind(
            body.request_id,
            body.payload_hash,
            body.prev_hash,
            body.claimed_count,
            body.actual_count,
            body.verdict
          )
          .run();
      } catch (err) {
        if (err && typeof err.message === "string" && err.message.includes("UNIQUE constraint failed")) {
          return jsonResponse(
            { ok: false, error: `Duplicate request_id: ${body.request_id}` },
            409
          );
        }
        console.error("D1 insert failed:", err);
        return jsonResponse(
          { ok: false, error: "Database write failed." },
          500
        );
      }

      return jsonResponse(
        {
          ok: true,
          id: result.meta.last_row_id,
          request_id: body.request_id,
          verdict: body.verdict,
        },
        201
      );
    }

    if (url.pathname === "/v1/sinks/assert") {
      if (request.method !== "POST") {
        return jsonResponse({ ok: false, error: "Method not allowed. Use POST." }, 405);
      }

      if (!env.INGEST_API_KEY) {
        return jsonResponse({ ok: false, error: "Server API key is not configured." }, 500);
      }
      const apiKey = request.headers.get("X-API-Key");
      if (!apiKey || apiKey !== env.INGEST_API_KEY) {
        return jsonResponse({ ok: false, error: "Unauthorized: invalid or missing API key." }, 401);
      }

      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error: "Invalid JSON body." }, 400);
      }

      const validationError = validateAssertBody(body);
      if (validationError !== null) {
        return jsonResponse({ ok: false, error: validationError }, 400);
      }

      const isPhantom = body.claimed_status === "SUCCESS" && body.actual_records === 0;
      const isUnexpected = body.claimed_status === "FAILED" && body.actual_records > 0;

      if (isPhantom || isUnexpected) {
        const verdict = isPhantom ? "PHANTOM_CLAIM" : "UNEXPECTED_WRITE";
        let alertSent = false;

        if (env.ALERT_WEBHOOK_URL) {
          try {
            const alertRes = await fetch(env.ALERT_WEBHOOK_URL, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                content: `ALERT [${verdict}] request_id=${body.request_id} claimed=${body.claimed_status} actual=${body.actual_records}`,
                request_id: body.request_id,
                verdict,
                claimed_status: body.claimed_status,
                actual_records: body.actual_records,
              }),
            });
            alertSent = alertRes.ok;
          } catch (err) {
            console.error("Webhook alert failed:", err);
          }
        }

        return jsonResponse(
          { ok: false, request_id: body.request_id, verdict, alert_sent: alertSent },
          409
        );
      }

      const verdict = body.claimed_status === "SUCCESS" ? "VERIFIED" : "CONFIRMED_FAILURE";
      return jsonResponse(
        { ok: true, request_id: body.request_id, verdict, alert_sent: false },
        200
      );
    }

    // Serve the static web/ checker page for all other routes
    return env.ASSETS.fetch(request);
  },
};
