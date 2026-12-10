(function () {
  var host = window.location.hostname;
  var isLocal = host === "127.0.0.1" || host === "localhost" || window.location.protocol === "file:";
  var localDefault =
    isLocal && window.location.port === "8001"
      ? window.location.origin + "/api/v1"
      : "http://127.0.0.1:8001/api/v1";

  window.WRITEFLOW_CLOUD_API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";
  window.WRITEFLOW_LOCAL_API_BASE = localDefault;
  window.WRITEFLOW_IS_LOCAL_HOST = isLocal;
  window.WRITEFLOW_API_BASE = isLocal
    ? localStorage.getItem("writeflow_api_base") || localDefault
    : window.WRITEFLOW_CLOUD_API_BASE;
})();
