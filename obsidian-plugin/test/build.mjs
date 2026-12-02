// Compiles the parts of the plugin that don't need Obsidian (src/runner.ts, src/view_model.ts) for the Node tests.
import esbuild from "esbuild";

for (const name of ["runner", "view_model"]) {
  await esbuild.build({
    entryPoints: [`src/${name}.ts`],
    bundle: true,
    platform: "node",
    format: "cjs",
    target: "node18",
    outfile: `test/out/${name}.cjs`,
    logLevel: "warning",
  });
}
