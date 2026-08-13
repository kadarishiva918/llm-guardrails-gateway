import { ExternalLink } from 'lucide-react'

export default function ApiDocs() {
  return (
    <div className="space-y-4 animate-fade-in">
      {/* Top bar */}
      <div className="flex items-center gap-3">
        <p className="text-xs text-text-secondary flex-1">
          Swagger UI served directly from the FastAPI backend.
          <a
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
            className="text-brand-600 hover:text-brand-700 inline-flex items-center gap-1 ml-1.5 font-medium"
          >
            Open in new tab <ExternalLink size={11} />
          </a>
        </p>
        <a
          href="http://127.0.0.1:8000/redoc"
          target="_blank"
          rel="noreferrer"
          className="btn-secondary text-xs"
        >
          ReDoc <ExternalLink size={11} />
        </a>
        <a
          href="http://127.0.0.1:8000/openapi.json"
          target="_blank"
          rel="noreferrer"
          className="btn-secondary text-xs"
        >
          OpenAPI JSON <ExternalLink size={11} />
        </a>
      </div>

      {/* Iframe wrapper */}
      <div className="card overflow-hidden" style={{ height: 'calc(100vh - 11rem)' }}>
        <iframe
          id="swagger-iframe"
          src="http://127.0.0.1:8000/docs"
          title="Swagger UI"
          className="w-full h-full border-0"
        />
      </div>
    </div>
  )
}
