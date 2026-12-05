const endpoint = "https://api.github.com/repos/stootoon/viso-surf-demo/dispatches";
const statuses = new Set(["favourable", "mixed", "unfavourable", "insufficient_evidence"]);

export default {
  async fetch(request, env) {
    if (!env.VISO_WEBHOOK_SECRET || !env.GITHUB_DISPATCH_TOKEN) {
      return new Response("Relay credentials are missing", { status: 503 });
    }
    if (request.headers.get("Authorization") !== `Bearer ${env.VISO_WEBHOOK_SECRET}`) {
      return new Response("Unauthorized", { status: 401 });
    }
    if (request.method !== "POST") {
      return new Response("Method not allowed", { status: 405, headers: { Allow: "POST" } });
    }

    const raw = await request.text();
    if (raw.length > 65536) return new Response("Payload too large", { status: 413 });
    let message;
    try {
      message = JSON.parse(raw || "{}");
    } catch {
      return new Response("Invalid JSON", { status: 400 });
    }
    // Connection probes have no analysis item or result to publish.
    if (!message?.item && !message?.aiResult && !message?.client_payload) {
      return Response.json({ connected: true });
    }

    const payload = message.client_payload ?? {
      filename: message.file?.name,
      tags: message.item?.tags,
      summary: message.aiResult?.summary ?? message.item?.summary,
    };
    const { filename, tags, summary } = payload;
    if (!/^(gwithian|perranporth|fistral)_\d{8}T\d{6}Z\.mp4$/.test(filename)
      || !Array.isArray(tags) || !tags.every((tag) => typeof tag === "string")
      || new Set(tags.filter((tag) => statuses.has(tag))).size !== 1
      || typeof summary !== "string" || !summary.trim() || summary.length > 1000) {
      return new Response("Invalid surf result: check filename, tags and summary", { status: 422 });
    }

    try {
      const result = await fetch(endpoint, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.GITHUB_DISPATCH_TOKEN}`,
          Accept: "application/vnd.github+json",
          "Content-Type": "application/json",
          "User-Agent": "First-Break-Viso-Relay",
        },
        body: JSON.stringify({ event_type: "viso_result", client_payload: { filename, tags, summary } }),
      });
      if (result.status === 204) return Response.json({ accepted: true });
      return new Response(`GitHub rejected dispatch (HTTP ${result.status})`, { status: 502 });
    } catch {
      return new Response("Could not reach GitHub", { status: 502 });
    }
  },
};
