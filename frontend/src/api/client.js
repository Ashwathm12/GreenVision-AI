const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api";

async function parseErrorResponse(response) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data?.detail)) {
      return data.detail.map((item) => item.msg || JSON.stringify(item)).join(", ");
    }
  } catch {
    // ignore JSON parse failure
  }
  return `Request failed with status ${response.status}`;
}

export async function fetchModels() {
  const res = await fetch(`${API_BASE_URL}/models`);
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}

export async function predictPest({ file, model = "beetle", conf = 0.05 }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("model", model);
  formData.append("conf", String(conf));

  const res = await fetch(`${API_BASE_URL}/predict`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }

  return res.json();
}

export async function comparePests({
  file,
  conf = 0.05,
  baselineModel = "baseline",
  ganModel = "gan",
}) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("conf", String(conf));
  formData.append("baseline_model", baselineModel);
  formData.append("gan_model", ganModel);

  const res = await fetch(`${API_BASE_URL}/compare`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }

  return res.json();
}
