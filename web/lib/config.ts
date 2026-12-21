// Settings come from environment variables (set them in Vercel > Settings > Environment Variables).
// See web/README.md for what each one is for.

export const config = {
  password: process.env.SEEDFACE_PASSWORD ?? "",
  sessionSecret: process.env.SESSION_SECRET ?? "",
  githubToken: process.env.SEEDFACE_GITHUB_TOKEN ?? "",
  repo: process.env.SEEDFACE_REPO ?? "mvonombogho/seedface",
  dataBranch: process.env.SEEDFACE_DATA_BRANCH ?? "seedface-data",
  workflowFile: process.env.SEEDFACE_WORKFLOW ?? "backtest.yml",
  workflowRef: process.env.SEEDFACE_WORKFLOW_REF ?? "main",
  /** Read made-up results from a local folder instead of GitHub, for trying the app on a computer.
   *  Never used on Vercel: the live app only ever shows real results from GitHub. */
  localData: process.env.VERCEL ? "" : (process.env.SEEDFACE_LOCAL_DATA ?? ""),
};

export function authProblems(): string[] {
  const out: string[] = [];
  if (config.password.length < 10) out.push("SEEDFACE_PASSWORD is missing or shorter than 10 characters.");
  if (config.sessionSecret.length < 32) out.push("SESSION_SECRET is missing or shorter than 32 characters.");
  return out;
}

export function dataProblems(): string[] {
  if (config.localData) return [];
  const out: string[] = [];
  if (!config.githubToken) out.push("SEEDFACE_GITHUB_TOKEN is not set, so the app can't read results or start runs.");
  if (!/^[\w.-]+\/[\w.-]+$/.test(config.repo)) out.push("SEEDFACE_REPO should look like owner/name.");
  return out;
}
