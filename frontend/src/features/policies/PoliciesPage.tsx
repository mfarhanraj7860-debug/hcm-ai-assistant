import { useState, type FormEvent } from "react";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { EmptyState } from "../../components/EmptyState";
import { ErrorNotice } from "../../components/ErrorNotice";
import { FormField } from "../../components/FormField";
import { Spinner } from "../../components/Spinner";
import { Table } from "../../components/Table";
import { apiRequest, ApiError, type DownloadedFile } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { Policy } from "../../lib/types";
import { usePolicies } from "./usePolicies";

export function PoliciesPage() {
  const { auth } = useAuth();
  const canManage =
    auth?.role === "credit_manager" || auth?.role === "product_owner";
  const { data, loading, error, reload } = usePolicies();
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const name = String(fields.get("name") || "").trim();
    const file = fields.get("file");
    if (!name || !(file instanceof File) || !file.name) {
      setActionError(
        new ApiError(422, "Please check the form values and try again."),
      );
      return;
    }
    const payload = new FormData();
    payload.set("name", name);
    payload.set("file", file);
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await apiRequest<Policy>("/policies/upload", {
        method: "POST",
        body: payload,
      });
      form.reset();
      setNotice("Policy uploaded as a draft.");
      await reload();
    } catch (failure) {
      setActionError(
        failure instanceof ApiError
          ? failure
          : new ApiError(
              0,
              "The service could not complete the request. Please try again.",
            ),
      );
    } finally {
      setBusy(false);
    }
  }

  async function activate(id: string) {
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await apiRequest<Policy>(`/policies/${encodeURIComponent(id)}/activate`, {
        method: "POST",
      });
      setNotice("Policy activated.");
      await reload();
    } catch (failure) {
      setActionError(
        failure instanceof ApiError
          ? failure
          : new ApiError(
              0,
              "The service could not complete the request. Please try again.",
            ),
      );
    } finally {
      setBusy(false);
    }
  }

  async function download(id: string) {
    setActionError(null);
    try {
      const file = await apiRequest<DownloadedFile>(
        `/policies/${encodeURIComponent(id)}/file`,
        { responseType: "file" },
      );
      const url = URL.createObjectURL(file.blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) {
      setActionError(
        failure instanceof ApiError
          ? failure
          : new ApiError(
              0,
              "The service could not complete the request. Please try again.",
            ),
      );
    }
  }

  return (
    <div className="mx-auto max-w-6xl">
      <p className="eyebrow">Company documents</p>
      <h1 className="page-heading">Policies</h1>
      {notice && (
        <div className="app-alert-success mb-5" role="status">
          {notice}
        </div>
      )}
      {actionError && <ErrorNotice error={actionError} />}
      {error && <ErrorNotice error={error} retry={() => void reload()} />}
      {canManage && (
        <Card className="mb-6">
          <h2 className="mb-5 text-lg font-semibold">Upload a draft</h2>
          <form className="grid gap-4 sm:max-w-xl" onSubmit={upload}>
            <FormField
              id="policy-name"
              name="name"
              label="Policy name"
              required
            />
            <FormField
              id="policy-file"
              name="file"
              label="PDF or Word file"
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              required
            />
            <Button className="justify-self-start" disabled={busy}>
              Upload
            </Button>
          </form>
        </Card>
      )}
      <Card>
        <h2 className="mb-5 text-lg font-semibold">Policy versions</h2>
        {loading && !data ? (
          <Spinner label="Loading policies…" />
        ) : data?.length ? (
          <Table
            headings={["Name", "Version", "Status", "Uploaded by", "Actions"]}
          >
            {data.map((policy) => (
              <tr key={policy.id}>
                <td>{policy.name}</td>
                <td>{policy.version}</td>
                <td>
                  <span
                    className={`status-badge ${policy.status === "active" ? "status-active" : ""}`}
                  >
                    {policy.status}
                  </span>
                </td>
                <td>{policy.uploaded_by}</td>
                <td>
                  {canManage ? (
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="secondary"
                        className="!min-h-9 !px-3 !text-sm"
                        onClick={() => void download(policy.id)}
                      >
                        Download
                      </Button>
                      {policy.status !== "active" && (
                        <Button
                          type="button"
                          className="!min-h-9 !px-3 !text-sm"
                          disabled={busy}
                          onClick={() => void activate(policy.id)}
                        >
                          Activate
                        </Button>
                      )}
                    </div>
                  ) : (
                    <span className="text-ink-muted">View only</span>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <EmptyState>No policies are available for this company.</EmptyState>
        )}
      </Card>
    </div>
  );
}
