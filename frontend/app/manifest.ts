import type {MetadataRoute} from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "CargoMatch",
    short_name: "CargoMatch",
    start_url: "/dashboard",
    scope: "/",
    display: "standalone",
    theme_color: "#102a4c",
    background_color: "#f5f7fb",
    icons: [192, 512].map(size => ({src: `/app-icon-blue-${size}.png?v=2`, sizes: `${size}x${size}`, type: "image/png"})),
  };
}
