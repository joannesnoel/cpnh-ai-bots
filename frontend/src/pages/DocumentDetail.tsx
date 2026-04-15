import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { type Document, getDocument, reprocessDocument, deleteDocument } from '../api/client';

const STATUS_COLORS: Record<string, string> = {
  pending: 'bg-yellow-100 text-yellow-800',
  processing: 'bg-blue-100 text-blue-800',
  ready: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
};

export default function DocumentDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [doc, setDoc] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchDoc = async () => {
    if (!id) return;
    try {
      const { data } = await getDocument(id);
      setDoc(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDoc();
    const interval = setInterval(fetchDoc, 3000);
    return () => clearInterval(interval);
  }, [id]);

  const handleReprocess = async () => {
    if (!id) return;
    await reprocessDocument(id);
    await fetchDoc();
  };

  const handleDelete = async () => {
    if (!id || !doc) return;
    if (!confirm(`Delete "${doc.filename}"? This cannot be undone.`)) return;
    await deleteDocument(id);
    navigate('/');
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;
  if (!doc) return <p className="text-gray-500">Document not found.</p>;

  return (
    <div>
      <Link to="/" className="text-sm text-blue-600 hover:underline mb-4 inline-block">
        &larr; Back to documents
      </Link>

      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <div className="flex items-start justify-between mb-6">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">{doc.filename}</h2>
            <span className={`inline-block mt-1 px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[doc.status] || ''}`}>
              {doc.status}
            </span>
          </div>
          <div className="flex gap-2">
            <button
              onClick={handleReprocess}
              className="border border-gray-300 rounded px-3 py-1.5 text-sm hover:bg-gray-50"
            >
              Reprocess
            </button>
            <button
              onClick={handleDelete}
              className="border border-red-300 text-red-600 rounded px-3 py-1.5 text-sm hover:bg-red-50"
            >
              Delete
            </button>
          </div>
        </div>

        <dl className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="text-gray-500">Content Type</dt>
            <dd className="text-gray-900 uppercase">{doc.content_type}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Chunks</dt>
            <dd className="text-gray-900">{doc.chunk_count ?? 'N/A'}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Uploaded</dt>
            <dd className="text-gray-900">{new Date(doc.uploaded_at).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Processed</dt>
            <dd className="text-gray-900">
              {doc.processed_at ? new Date(doc.processed_at).toLocaleString() : 'Not yet'}
            </dd>
          </div>
        </dl>

        {doc.error_message && (
          <div className="mt-4 bg-red-50 border border-red-200 rounded p-3">
            <p className="text-sm text-red-700 font-medium">Error</p>
            <p className="text-sm text-red-600 mt-1">{doc.error_message}</p>
          </div>
        )}
      </div>
    </div>
  );
}
