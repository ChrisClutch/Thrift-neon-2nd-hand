export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/map-config") {
      const token = env.MAPBOX_PUBLIC_TOKEN || "";
      return Response.json({ token: token.startsWith("pk.") ? token : "" }, { headers: { "Cache-Control": "no-store" } });
    }
    if (url.pathname.startsWith("/api/")) {
      return Response.json({ error: "Endpoint not implemented" }, { status: 501 });
    }
    return env.ASSETS.fetch(request);
  }
};
