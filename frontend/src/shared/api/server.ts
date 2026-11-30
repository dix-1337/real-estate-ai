import "server-only";

import { getBackendOrigin } from "./backend-origin";
import { getJson, type JsonGetPath } from "./get-json";

export function getServerJson<Path extends JsonGetPath>(path: Path) {
  return getJson(path, getBackendOrigin());
}
