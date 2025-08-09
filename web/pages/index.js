import { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export default function Home() {
  const [figmaUrl, setFigmaUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState('')
  const [reportPath, setReportPath] = useState('')
  const [fullMarkdown, setFullMarkdown] = useState('')
  const [showReport, setShowReport] = useState(false)
  const [fadeIn, setFadeIn] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setFadeIn(true), 50)
    return () => clearTimeout(t)
  }, [])

  async function onAnalyze() {
    setError('')
    setPreview('')
    setReportPath('')

    if (!figmaUrl.trim()) {
      setError('Please paste a Figma prototype URL.')
      return
    }

    try {
      setLoading(true)
      const res = await fetch('http://localhost:5000/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ figma_url: figmaUrl.trim() }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data?.error || 'Request failed')
      }
      setPreview(data.preview || '')
      setReportPath(data.report_path || '')
      // Fetch full markdown to display inline
      if (data.report_path) {
        try {
          // If server returned absolute fs path, derive filename and call /reports/:file
          let url = data.report_path
          let filename = url.split('/').pop()
          const res2 = await fetch(`http://localhost:5000/reports/${filename}`)
          const md = await res2.text()
          setFullMarkdown(md)
          setShowReport(true)
        } catch {}
      }
    } catch (e) {
      setError(e.message || 'Something went wrong')
    } finally {
      setLoading(false)
    }
  }

  if (showReport && fullMarkdown) {
    return (
      <div className="min-h-screen w-full p-4 sm:p-8">
        <div className="mx-auto mb-4 flex max-w-5xl items-center justify-between">
          <h1 className="text-xl font-semibold text-slate-900">UXRay – Report</h1>
          <button
            onClick={() => setShowReport(false)}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-slate-700 shadow-sm transition hover:bg-slate-50"
          >
            ← Back
          </button>
        </div>
        <div className="mx-auto max-w-5xl rounded-xl bg-white p-6 shadow-xl">
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            className="prose prose-slate lg:prose-lg max-w-none"
            components={{
              code: ({inline, className, children, ...props}) => (
                inline ? (
                  <code className="rounded bg-slate-100 px-1 py-0.5 text-sm" {...props}>{children}</code>
                ) : (
                  <pre className="my-3 overflow-auto rounded bg-slate-900 p-4 text-slate-100"><code {...props}>{children}</code></pre>
                )
              ),
              a: ({node, ...props}) => <a className="text-indigo-600 underline decoration-indigo-300 underline-offset-2 hover:text-indigo-700" target="_blank" rel="noreferrer" {...props} />,
            }}
          >
            {fullMarkdown}
          </ReactMarkdown>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className={`w-full max-w-2xl transform transition duration-500 ${fadeIn ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2'}`}>
        {error && (
          <div className="mb-4 rounded-lg border border-red-300 bg-red-50 p-4 text-red-800">
            {error}
          </div>
        )}

        <div className="rounded-xl bg-white p-8 shadow-xl transition hover:scale-[1.01]">
          <h1 className="text-3xl font-bold text-slate-900">UXRay – Figma Prototype Auditor</h1>
          <p className="mt-2 text-slate-600">Paste your Figma prototype link below to run a UX audit</p>

          <div className="mt-6 space-y-3">
            <input
              type="url"
              placeholder="https://www.figma.com/file/FILE_KEY/Name"
              className="w-full rounded-lg border border-slate-200 p-3 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              value={figmaUrl}
              onChange={(e) => setFigmaUrl(e.target.value)}
            />
            <button
              onClick={onAnalyze}
              disabled={loading}
              className={`relative inline-flex items-center justify-center rounded-lg px-5 py-3 font-medium text-white transition focus:outline-none focus:ring-2 focus:ring-indigo-300 ${loading ? 'opacity-80' : ''}`}
              style={{
                backgroundImage: 'linear-gradient(135deg, #6366F1 0%, #8B5CF6 50%, #EC4899 100%)',
              }}
            >
              <span className="absolute inset-0 rounded-lg animate-pulseGlow" aria-hidden></span>
              <span className="relative">{loading ? 'Analyzing prototype' : 'Analyze Prototype'}</span>
            </button>
          </div>

          {loading && (
            <div className="mt-6 flex items-center space-x-3 text-slate-700">
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent"></div>
              <p className="loading-dots">Analyzing your prototype</p>
            </div>
          )}

          {!loading && preview && (
            <div className="mt-8">
              <h2 className="text-lg font-semibold text-slate-900">Preview</h2>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{preview}</p>
            </div>
          )}

          {/* Full report shown in dedicated full-page view */}
        </div>
      </div>
    </div>
  )
}



