// Bundles src/main.ts into main.js, the file Obsidian loads. `npm run build` for a release, `npm run dev` to watch.
import esbuild from "esbuild";
import builtins from "builtin-modules";

const production = process.argv[2] === "production";
const ctx = await esbuild.context({
  entryPoints: ["src/main.ts"],
  bundle: true,
  external: ["obsidian", "electron", ...builtins],
  format: "cjs",
  target: "es2020",
  sourcemap: production ? false : "inline",
  treeShaking: true,
  outfile: "main.js",
  logLevel: "info",
});
if (production) {
  await ctx.rebuild();
  process.exit(0);
} else {
  await ctx.watch();
}
