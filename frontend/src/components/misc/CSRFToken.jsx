// Source - https://stackoverflow.com/a/50735730
// Posted by orvi, modified by community. See post 'Timeline' for change history
// Retrieved 2026-11-06, License - CC BY-SA 4.0

import getCookie from "../../utils/getCookie";

const CSRFToken = () => {
  const csrftoken = getCookie("csrftoken") || "";
  return <input type="hidden" name="csrfmiddlewaretoken" value={csrftoken} />;
};

export default CSRFToken;
