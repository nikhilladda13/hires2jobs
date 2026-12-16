/** @type {import('next').NextConfig} */
const API = process.env.H2J_API || "http://127.0.0.1:8000";
export default {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};
