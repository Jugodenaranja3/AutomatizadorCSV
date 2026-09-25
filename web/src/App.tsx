import { useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type BCRPSeries = {
  code: string
  name: string
  start_period: string
  end_period: string
  last_update: string
}

type AnalyzeResponse = {
  source: string
  dataset_name: string
  frequency: string
  series_count: number
  source_url: string
  available_range: {
    start: string | null
    end: string | null
  }
  series: BCRPSeries[]
}

type ProcessResponse = {
  status: string
  source: string
  dataset_name: string
  frequency: string
  series_count: number
  batch_count: number
  period_count: number
  flattened_rows: number
  range: {
    start: string
    end: string
  }
  validation: {
    expected_rows: number
    obtained_rows: number
    missing_values: number
    status: string
  }
  file: {
    id: string
    download_url: string
  }
}

type RangeMode = 'full' | 'custom'

const API_BASE_URL = 'http://127.0.0.1:8000'

function apiPeriodToMonthInput(
  period: string | null,
): string {
  if (!period) {
    return ''
  }

  const [year, month] = period.split('-')

  return `${year}-${String(
    Number(month),
  ).padStart(2, '0')}`
}

function monthInputToApiPeriod(
  value: string,
): string {
  const [year, month] = value.split('-')

  return `${year}-${Number(month)}`
}

function App() {
  const [url, setUrl] = useState(
    'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/tasas-de-interes-m',
  )

  const [dataset, setDataset] =
    useState<AnalyzeResponse | null>(null)

  const [result, setResult] =
    useState<ProcessResponse | null>(null)

  const [rangeMode, setRangeMode] =
    useState<RangeMode>('full')

  const [startPeriod, setStartPeriod] =
    useState('')

  const [endPeriod, setEndPeriod] =
    useState('')

  const [analyzing, setAnalyzing] =
    useState(false)

  const [processing, setProcessing] =
    useState(false)

  const [error, setError] = useState('')

  const analyze = async (
    event: FormEvent,
  ) => {
    event.preventDefault()

    setAnalyzing(true)
    setError('')
    setDataset(null)
    setResult(null)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/bcrp/analyze`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            url: url.trim(),
          }),
        },
      )

      const body = await response.json()

      if (!response.ok) {
        throw new Error(
          body.detail ??
            'No fue posible analizar el recurso.',
        )
      }

      const analyzed =
        body as AnalyzeResponse

      setDataset(analyzed)

      setStartPeriod(
        apiPeriodToMonthInput(
          analyzed.available_range.start,
        ),
      )

      setEndPeriod(
        apiPeriodToMonthInput(
          analyzed.available_range.end,
        ),
      )

      setRangeMode('full')
    } catch (err) {
      if (err instanceof Error) {
        setError(err.message)
      } else {
        setError(
          'Ocurrió un error inesperado.',
        )
      }
    } finally {
      setAnalyzing(false)
    }
  }

  const processDataset = async () => {
    if (!dataset) {
      return
    }

    setProcessing(true)
    setError('')
    setResult(null)

    try {
      if (
        rangeMode === 'custom' &&
        (!startPeriod || !endPeriod)
      ) {
        throw new Error(
          'Selecciona el periodo inicial y final.',
        )
      }

      if (
        rangeMode === 'custom' &&
        startPeriod > endPeriod
      ) {
        throw new Error(
          'El periodo inicial no puede ser posterior al periodo final.',
        )
      }

      const payload =
        rangeMode === 'full'
          ? {
              url: dataset.source_url,
              start_period: null,
              end_period: null,
            }
          : {
              url: dataset.source_url,
              start_period:
                monthInputToApiPeriod(
                  startPeriod,
                ),
              end_period:
                monthInputToApiPeriod(
                  endPeriod,
                ),
            }

      const response = await fetch(
        `${API_BASE_URL}/api/bcrp/process`,
        {
          method: 'POST',
          headers: {
            'Content-Type':
              'application/json',
          },
          body: JSON.stringify(payload),
        },
      )

      const body = await response.json()

      if (!response.ok) {
        throw new Error(
          body.detail ??
            'No fue posible procesar el recurso.',
        )
      }

      setResult(
        body as ProcessResponse,
      )
    } catch (err) {
      if (err instanceof Error) {
        setError(err.message)
      } else {
        setError(
          'Ocurrió un error inesperado.',
        )
      }
    } finally {
      setProcessing(false)
    }
  }

  const downloadUrl = result
    ? `${API_BASE_URL}${result.file.download_url}`
    : ''

  return (
    <main className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            A
          </div>

          <div>
            <strong>
              AutomatizadorCSV
            </strong>

            <span>
              Procesamiento de datasets
              estadísticos
            </span>
          </div>
        </div>

        <div className="source-badge">
          BCRP MVP
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">
            AUTOMATIZACIÓN DE DATOS
          </span>

          <h1>
            Convierte datasets del BCRP
            en información lista para usar.
          </h1>

          <p>
            Ingresa la URL de un recurso de
            BCRPData. El sistema detectará
            automáticamente sus series,
            frecuencia y periodo disponible.
          </p>
        </div>

        <form
          className="analyze-card"
          onSubmit={analyze}
        >
          <label htmlFor="url">
            URL del recurso BCRP
          </label>

          <div className="input-row">
            <input
              id="url"
              type="url"
              value={url}
              onChange={(event) =>
                setUrl(
                  event.target.value,
                )
              }
              placeholder="https://estadisticas.bcrp.gob.pe/..."
              required
            />

            <button
              type="submit"
              disabled={analyzing}
            >
              {analyzing
                ? 'Analizando...'
                : 'Analizar recurso'}
            </button>
          </div>

          <p className="helper">
            El MVP actual procesa recursos
            mensuales de BCRPData.
          </p>
        </form>
      </section>

      {error && (
        <section className="message error">
          <strong>
            No se pudo completar la operación
          </strong>

          <span>{error}</span>
        </section>
      )}

      {dataset && (
        <section className="results">
          <div className="section-heading">
            <div>
              <span className="eyebrow">
                RECURSO DETECTADO
              </span>

              <h2>
                {dataset.dataset_name}
              </h2>
            </div>

            <span className="status">
              Analizado correctamente
            </span>
          </div>

          <div className="summary-grid">
            <article className="summary-card">
              <span>Fuente</span>
              <strong>
                {dataset.source}
              </strong>
            </article>

            <article className="summary-card">
              <span>Frecuencia</span>
              <strong className="capitalize">
                {dataset.frequency}
              </strong>
            </article>

            <article className="summary-card">
              <span>
                Series detectadas
              </span>

              <strong>
                {dataset.series_count}
              </strong>
            </article>

            <article className="summary-card">
              <span>
                Periodo disponible
              </span>

              <strong>
                {dataset.available_range.start ??
                  '—'}
                {' → '}
                {dataset.available_range.end ??
                  '—'}
              </strong>
            </article>
          </div>

          <div className="series-panel">
            <div className="series-header">
              <div>
                <h3>
                  Series encontradas
                </h3>

                <p>
                  Series estadísticas
                  asociadas al recurso
                  seleccionado.
                </p>
              </div>

              <span>
                {dataset.series.length}{' '}
                series
              </span>
            </div>

            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Serie</th>
                    <th>Desde</th>
                    <th>Hasta</th>
                    <th>
                      Última actualización
                    </th>
                  </tr>
                </thead>

                <tbody>
                  {dataset.series.map(
                    (series) => (
                      <tr
                        key={
                          series.code
                        }
                      >
                        <td>
                          <code>
                            {
                              series.code
                            }
                          </code>
                        </td>

                        <td>
                          {
                            series.name
                          }
                        </td>

                        <td>
                          {
                            series.start_period
                          }
                        </td>

                        <td>
                          {
                            series.end_period
                          }
                        </td>

                        <td>
                          {
                            series.last_update
                          }
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="process-panel">
            <div className="process-heading">
              <div>
                <span className="eyebrow">
                  PROCESAMIENTO
                </span>

                <h3>
                  Selecciona el periodo
                  que deseas aplanar
                </h3>

                <p>
                  Puedes procesar todo el
                  histórico disponible o
                  solamente un rango.
                </p>
              </div>
            </div>

            <div className="range-options">
              <label
                className={
                  rangeMode === 'full'
                    ? 'range-option active'
                    : 'range-option'
                }
              >
                <input
                  type="radio"
                  name="range-mode"
                  checked={
                    rangeMode === 'full'
                  }
                  onChange={() =>
                    setRangeMode('full')
                  }
                />

                <div>
                  <strong>
                    Todo el periodo
                  </strong>

                  <span>
                    {
                      dataset
                        .available_range
                        .start
                    }
                    {' → '}
                    {
                      dataset
                        .available_range
                        .end
                    }
                  </span>
                </div>
              </label>

              <label
                className={
                  rangeMode === 'custom'
                    ? 'range-option active'
                    : 'range-option'
                }
              >
                <input
                  type="radio"
                  name="range-mode"
                  checked={
                    rangeMode ===
                    'custom'
                  }
                  onChange={() =>
                    setRangeMode(
                      'custom',
                    )
                  }
                />

                <div>
                  <strong>
                    Rango personalizado
                  </strong>

                  <span>
                    Seleccionar meses
                    específicos
                  </span>
                </div>
              </label>
            </div>

            {rangeMode === 'custom' && (
              <div className="date-grid">
                <label>
                  <span>
                    Periodo inicial
                  </span>

                  <input
                    type="month"
                    value={startPeriod}
                    min={apiPeriodToMonthInput(
                      dataset.available_range.start,
                    )}
                    max={apiPeriodToMonthInput(
                      dataset.available_range.end,
                    )}
                    onChange={(event) =>
                      setStartPeriod(
                        event.target.value,
                      )
                    }
                  />
                </label>

                <div className="date-arrow">
                  →
                </div>

                <label>
                  <span>
                    Periodo final
                  </span>

                    <input
                      type="month"
                      value={endPeriod}
                      min={apiPeriodToMonthInput(
                        dataset.available_range.start,
                      )}
                      max={apiPeriodToMonthInput(
                        dataset.available_range.end,
                      )}
                      onChange={(event) =>
                        setEndPeriod(
                          event.target.value,
                        )
                      }
                    />
                </label>
              </div>
            )}

            <div className="process-actions">
              <div>
                <strong>
                  El archivo incluirá
                </strong>

                <span>
                  Original, aplanado,
                  metadatos y validación.
                </span>
              </div>

              <button
                type="button"
                className="process-button"
                onClick={
                  processDataset
                }
                disabled={
                  processing
                }
              >
                {processing
                  ? 'Procesando...'
                  : 'Procesar y aplanar'}
              </button>
            </div>
          </div>

          {processing && (
            <div className="processing-box">
              <div className="spinner" />

              <div>
                <strong>
                  Procesando dataset
                </strong>

                <span>
                  Consultando BCRP,
                  consolidando series y
                  generando el Excel...
                </span>
              </div>
            </div>
          )}

          {result && (
            <div className="result-panel">
              <div className="result-heading">
                <div>
                  <span className="eyebrow">
                    PROCESO COMPLETADO
                  </span>

                  <h3>
                    Archivo preparado
                    correctamente
                  </h3>

                  <p>
                    El dataset fue
                    descargado, aplanado y
                    validado.
                  </p>
                </div>

                <span className="success-check">
                  ✓
                </span>
              </div>

              <div className="result-grid">
                <article>
                  <span>
                    Periodos
                  </span>

                  <strong>
                    {
                      result.period_count
                    }
                  </strong>
                </article>

                <article>
                  <span>
                    Series
                  </span>

                  <strong>
                    {
                      result.series_count
                    }
                  </strong>
                </article>

                <article>
                  <span>
                    Filas aplanadas
                  </span>

                  <strong>
                    {
                      result.flattened_rows
                    }
                  </strong>
                </article>

                <article>
                  <span>
                    Lotes API
                  </span>

                  <strong>
                    {
                      result.batch_count
                    }
                  </strong>
                </article>
              </div>

              <div className="validation-box">
                <div>
                  <span>
                    Validación
                  </span>

                  <strong
                    className={
                      result.validation
                        .status === 'OK'
                        ? 'validation-ok'
                        : 'validation-error'
                    }
                  >
                    {
                      result.validation
                        .status
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Filas esperadas
                  </span>

                  <strong>
                    {
                      result.validation
                        .expected_rows
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Filas obtenidas
                  </span>

                  <strong>
                    {
                      result.validation
                        .obtained_rows
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Valores ausentes
                  </span>

                  <strong>
                    {
                      result.validation
                        .missing_values
                    }
                  </strong>
                </div>
              </div>

              {result.validation
                .missing_values > 0 && (
                <div className="warning-box">
                  <strong>
                    Datos ausentes en la
                    fuente
                  </strong>

                  <span>
                    Se encontraron{' '}
                    {
                      result.validation
                        .missing_values
                    }{' '}
                    valores sin dato. El
                    sistema no los reemplazó
                    ni inventó valores.
                  </span>
                </div>
              )}

              <div className="download-row">
                <div>
                  <span>
                    Rango procesado
                  </span>

                  <strong>
                    {
                      result.range.start
                    }
                    {' → '}
                    {
                      result.range.end
                    }
                  </strong>
                </div>

                <a
                  className="download-button"
                  href={downloadUrl}
                >
                  Descargar Excel
                </a>
              </div>
            </div>
          )}
        </section>
      )}
    </main>
  )
}

export default App