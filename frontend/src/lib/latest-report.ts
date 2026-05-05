const LATEST_REPORT_ID_KEY = "signaldeck.latestReportId";
export const LATEST_REPORT_UPDATED_EVENT = "signaldeck:latest-report-updated";

export function getLatestReportId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(LATEST_REPORT_ID_KEY);
}

export function setLatestReportId(reportId: string | number): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(LATEST_REPORT_ID_KEY, String(reportId));
  window.dispatchEvent(new CustomEvent(LATEST_REPORT_UPDATED_EVENT));
}
