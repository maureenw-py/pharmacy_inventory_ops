// Source - https://stackoverflow.com/a/50735730
// Posted by orvi, modified by community. See post 'Timeline' for change history
// Retrieved 2026-11-06, License - CC BY-SA 4.0

import React, { useState, useEffect } from "react";
import getCookie from "../utils/getCookie";

const CSRFToken = () => {
  const [csrftoken, setCsrftoken] = useState("");

  useEffect(() => {
    const token = getCookie("csrftoken");
    setCsrftoken(token || "");
  }, []);

  return <input type="hidden" name="csrfmiddlewaretoken" value={csrftoken} />;
};

export default CSRFToken;
