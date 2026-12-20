import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { API_BASE_URL } from '@/api/client';

interface ExportMenuProps {
  csvPath?: string;
  pdfPath?: string;
  filenamePrefix?: string;
}

async function downloadWithAuth(path: string, filename: string) {
  const token = localStorage.getItem('access_token');
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new Error('Export failed');
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function ExportMenu({ csvPath, pdfPath, filenamePrefix = 'export' }: ExportMenuProps) {
  return (
    <div className="inline-flex items-center gap-1.5">
      {csvPath && (
        <button
          type="button"
          onClick={() => downloadWithAuth(csvPath, `${filenamePrefix}.csv`)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-charcoal hover:bg-slate-50"
        >
          <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-600" /> Export CSV
        </button>
      )}
      {pdfPath && (
        <button
          type="button"
          onClick={() => downloadWithAuth(pdfPath, `${filenamePrefix}.pdf`)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-charcoal hover:bg-slate-50"
        >
          <FileText className="h-3.5 w-3.5 text-red-600" /> Export PDF
        </button>
      )}
    </div>
  );
}

export async function downloadProtectedFile(path: string, filename: string) {
  return downloadWithAuth(path, filename);
}
export { Download };
