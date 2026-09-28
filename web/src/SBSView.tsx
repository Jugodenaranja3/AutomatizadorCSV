import {
  useEffect,
  useMemo,
  useState,
} from 'react'

type SBSViewProps = {
  onSwitchToBcrp: () => void
}

type SBSReportOption = {
  code: string
  name: string
  frequency: string
  family: string
  source_url: string
}

type SBSReportsResponse = {
  source: string
  report_count: number
  reports: SBSReportOption[]
}

type SBSPeriodOption = {
  period: string
  year: number
  month: number
  month_name: string
  filename: string
}

type SBSPeriodsResponse = {
  source: string
  report_code: string
  source_url: string
  available_range: {
    start: string | null
    end: string | null
  }
  period_count: number
  periods: SBSPeriodOption[]
}

type SBSProcessResponse = {
  status: string
  source: string
  report_code: string
  report_name: string
  family: string
  frequency: string
  resource_count: number
  report_count: number
  observation_count: number
  flattened_rows: number
  range: {
    start: string
    end: string
  }
  missing_periods: string[]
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

const API_BASE_URL =
  'http://127.0.0.1:8000'

function getErrorMessage(
  body: unknown,
  fallback: string,
): string {
  if (
    typeof body === 'object' &&
    body !== null &&
    'detail' in body
  ) {
    const detail = (
      body as {
        detail?: unknown
      }
    ).detail

    if (
      typeof detail === 'string'
    ) {
      return detail
    }
  }

  return fallback
}

async function getJson<T>(
  path: string,
): Promise<T> {
  const response =
    await fetch(
      `${API_BASE_URL}${path}`,
    )

  const body =
    await response.json() as unknown

  if (!response.ok) {
    throw new Error(
      getErrorMessage(
        body,
        'No fue posible completar la operación.',
      ),
    )
  }

  return body as T
}

async function postJson<T>(
  path: string,
  payload: unknown,
): Promise<T> {
  const response =
    await fetch(
      `${API_BASE_URL}${path}`,
      {
        method: 'POST',
        headers: {
          'Content-Type':
            'application/json',
        },
        body: JSON.stringify(
          payload,
        ),
      },
    )

  const body =
    await response.json() as unknown

  if (!response.ok) {
    throw new Error(
      getErrorMessage(
        body,
        'No fue posible procesar los datos SBS.',
      ),
    )
  }

  return body as T
}

function SBSView({
  onSwitchToBcrp,
}: SBSViewProps) {
  const [
    reports,
    setReports,
  ] = useState<
    SBSReportOption[]
  >([])

  const [
    selectedReportCode,
    setSelectedReportCode,
  ] = useState('')

  const [
    periodDiscovery,
    setPeriodDiscovery,
  ] = useState<
    SBSPeriodsResponse | null
  >(null)

  const [
    startPeriod,
    setStartPeriod,
  ] = useState('')

  const [
    endPeriod,
    setEndPeriod,
  ] = useState('')

  const [
    processResult,
    setProcessResult,
  ] = useState<
    SBSProcessResponse | null
  >(null)

  const [
    loadingReports,
    setLoadingReports,
  ] = useState(true)

  const [
    loadingPeriods,
    setLoadingPeriods,
  ] = useState(false)

  const [
    processing,
    setProcessing,
  ] = useState(false)

  const [
    downloading,
    setDownloading,
  ] = useState(false)

  const [
    error,
    setError,
  ] = useState('')

  useEffect(() => {
    let cancelled = false

    const loadReports =
      async () => {
        try {
          const response =
            await getJson<
              SBSReportsResponse
            >(
              '/api/sbs/reports',
            )

          if (cancelled) {
            return
          }

          setReports(
            response.reports,
          )
        } catch (err) {
          if (cancelled) {
            return
          }

          if (
            err instanceof Error
          ) {
            setError(
              err.message,
            )
          } else {
            setError(
              'Ocurrió un error inesperado.',
            )
          }
        } finally {
          if (!cancelled) {
            setLoadingReports(
              false,
            )
          }
        }
      }

    void loadReports()

    return () => {
      cancelled = true
    }
  }, [])

  const selectedReport =
    reports.find(
      (report) =>
        report.code ===
        selectedReportCode,
    ) ?? null

    const availablePeriods =
    useMemo(
        () =>
        periodDiscovery
            ?.periods ?? [],
        [
        periodDiscovery,
        ],
  )

  const validEndPeriods =
    availablePeriods.filter(
      (period) =>
        !startPeriod ||
        period.period >=
          startPeriod,
    )

  const validStartPeriods =
    availablePeriods.filter(
      (period) =>
        !endPeriod ||
        period.period <=
          endPeriod,
    )

  const selectedPublishedPeriods =
    useMemo(
      () =>
        availablePeriods.filter(
          (period) =>
            (
              !startPeriod ||
              period.period >=
                startPeriod
            ) &&
            (
              !endPeriod ||
              period.period <=
                endPeriod
            ),
        ),
      [
        availablePeriods,
        startPeriod,
        endPeriod,
      ],
    )

  const selectReport =
    async (
      report:
        SBSReportOption,
    ) => {
      setSelectedReportCode(
        report.code,
      )

      setPeriodDiscovery(
        null,
      )

      setStartPeriod('')
      setEndPeriod('')
      setProcessResult(null)
      setError('')

      setLoadingPeriods(
        true,
      )

      try {
        const response =
          await getJson<
            SBSPeriodsResponse
          >(
            '/api/sbs/reports/' +
              encodeURIComponent(
                report.code,
              ) +
              '/periods',
          )

        setPeriodDiscovery(
          response,
        )

        const latestPeriod =
          response
            .periods[
              response
                .periods
                .length - 1
            ]
            ?.period ?? ''

        /*
         * Por seguridad no seleccionamos
         * automáticamente todo el histórico.
         *
         * El reporte se abre inicialmente
         * solamente en el último periodo
         * realmente publicado.
         */
        setStartPeriod(
          latestPeriod,
        )

        setEndPeriod(
          latestPeriod,
        )
      } catch (err) {
        if (
          err instanceof Error
        ) {
          setError(
            err.message,
          )
        } else {
          setError(
            'Ocurrió un error inesperado.',
          )
        }
      } finally {
        setLoadingPeriods(
          false,
        )
      }
    }

  const changeStartPeriod =
    (
      value: string,
    ) => {
      setStartPeriod(
        value,
      )

      setProcessResult(
        null,
      )

      setError('')
    }

  const changeEndPeriod =
    (
      value: string,
    ) => {
      setEndPeriod(
        value,
      )

      setProcessResult(
        null,
      )

      setError('')
    }

  const processData =
    async () => {
      if (
        !selectedReport ||
        !startPeriod ||
        !endPeriod
      ) {
        return
      }

      setProcessing(true)
      setProcessResult(null)
      setError('')

      try {
        const response =
          await postJson<
            SBSProcessResponse
          >(
            '/api/sbs/process',
            {
              report_code:
                selectedReport.code,
              start_period:
                startPeriod,
              end_period:
                endPeriod,
            },
          )

        setProcessResult(
          response,
        )
      } catch (err) {
        if (
          err instanceof Error
        ) {
          setError(
            err.message,
          )
        } else {
          setError(
            'Ocurrió un error inesperado.',
          )
        }
      } finally {
        setProcessing(false)
      }
    }

  const downloadExcel =
    async () => {
      if (!processResult) {
        return
      }

      setDownloading(true)
      setError('')

      try {
        const response =
          await fetch(
            (
              API_BASE_URL +
              processResult
                .file
                .download_url
            ),
          )

        if (!response.ok) {
          let body: unknown = null

          try {
            body =
              await response.json()
          } catch {
            body = null
          }

          throw new Error(
            getErrorMessage(
              body,
              'No fue posible descargar el Excel SBS.',
            ),
          )
        }

        const blob =
          await response.blob()

        const objectUrl =
          URL.createObjectURL(
            blob,
          )

        const link =
          document.createElement(
            'a',
          )

        link.href =
          objectUrl

        link.download =
          (
            `SBS_${processResult.report_code}_` +
            `${processResult.range.start}_` +
            `${processResult.range.end}.xlsx`
          )

        document.body.appendChild(
          link,
        )

        link.click()

        link.remove()

        URL.revokeObjectURL(
          objectUrl,
        )
      } catch (err) {
        if (
          err instanceof Error
        ) {
          setError(
            err.message,
          )
        } else {
          setError(
            'Ocurrió un error inesperado.',
          )
        }
      } finally {
        setDownloading(false)
      }
    }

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
              Procesamiento de datasets estadísticos
            </span>
          </div>
        </div>

        <div
          className="source-switcher"
          aria-label="Fuente de datos"
        >
          <button
            type="button"
            className="source-tab"
            onClick={
              onSwitchToBcrp
            }
          >
            BCRP
          </button>

          <button
            type="button"
            className="source-tab active"
          >
            SBS
          </button>
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">
            AUTOMATIZACIÓN DE DATOS
          </span>

          <h1>
            Estadísticas SBS a formato
            aplanado y listo para usar.
          </h1>

          <p>
            Selecciona un reporte SBS
            previamente validado. El
            sistema descubre los archivos
            realmente publicados, procesa
            los XLS oficiales y genera el
            resultado aplanado.
          </p>
        </div>

        <div className="analyze-card">
          <label>
            Fuente oficial
          </label>

          <div className="sbs-source-summary">
            <strong>
              Superintendencia de Banca,
              Seguros y AFP
            </strong>

            <span>
              SBS · Perú
            </span>
          </div>

          <p className="helper">
            Solo se muestran reportes que
            ya fueron auditados y
            procesados correctamente.
          </p>
        </div>
      </section>

      {
        error && (
          <section className="message error">
            <strong>
              No se pudo completar la operación
            </strong>

            <span>
              {error}
            </span>
          </section>
        )
      }

      <section className="navigator">
        <div className="navigator-heading">
          <div>
            <span className="eyebrow">
              DESCUBRIMIENTO SBS
            </span>

            <h2>
              Selecciona el reporte estadístico
              que deseas procesar
            </h2>

            <p>
              Cada opción corresponde a un
              tipo de reporte SBS auditado.
              El código oficial se conserva
              solamente como trazabilidad.
            </p>
          </div>
        </div>

        <div className="navigator-block">
          <div className="step-heading">
            <span className="step-number">
              1
            </span>

            <div>
              <strong>
                Reporte
              </strong>

              <span>
                Selecciona uno de los
                reportes soportados.
              </span>
            </div>
          </div>

          {
            loadingReports
              ? (
                  <div className="inline-loading">
                    <div className="spinner" />

                    <span>
                      Consultando reportes
                      SBS disponibles...
                    </span>
                  </div>
                )
              : reports.length > 0
                ? (
                    <div className="frequency-grid">
                      {
                        reports.map(
                          (report) => {
                            const active =
                              report.code ===
                              selectedReportCode

                            return (
                              <button
                                key={
                                  report.code
                                }
                                type="button"
                                className={
                                  [
                                    'frequency-card',
                                    'sbs-report-card',
                                    active
                                      ? 'active'
                                      : '',
                                  ]
                                    .filter(
                                      Boolean,
                                    )
                                    .join(
                                      ' ',
                                    )
                                }
                                disabled={
                                  loadingPeriods ||
                                  processing
                                }
                                onClick={
                                  () => {
                                    void selectReport(
                                      report,
                                    )
                                  }
                                }
                              >
                                <span className="sbs-report-name">
                                  {
                                    report.name
                                  }
                                </span>

                                <span className="sbs-report-code">
                                  Código SBS: {
                                    report.code
                                  }
                                </span>

                                <span className="frequency-state">
                                  {
                                    active
                                      ? 'Seleccionado'
                                      : 'Disponible'
                                  }
                                </span>
                              </button>
                            )
                          },
                        )
                      }
                    </div>
                  )
                : (
                    <p className="empty-state">
                      No existen reportes SBS
                      habilitados actualmente.
                    </p>
                  )
          }
        </div>

        {
          selectedReport && (
            <div className="navigator-block">
              <div className="step-heading">
                <span className="step-number">
                  2
                </span>

                <div>
                  <strong>
                    Periodos publicados
                  </strong>

                  <span>
                    El rango proviene del
                    discovery oficial SBS.
                  </span>
                </div>
              </div>

              {
                loadingPeriods
                  ? (
                      <div className="inline-loading">
                        <div className="spinner" />

                        <span>
                          Descubriendo archivos
                          históricos SBS...
                        </span>
                      </div>
                    )
                  : periodDiscovery
                    ? (
                        <>
                          <div className="category-summary">
                            <div>
                              <span>
                                Código SBS
                              </span>

                              <strong>
                                {
                                  selectedReport.code
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Frecuencia
                              </span>

                              <strong className="capitalize">
                                {
                                  selectedReport
                                    .frequency
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Inicio disponible
                              </span>

                              <strong>
                                {
                                  periodDiscovery
                                    .available_range
                                    .start ??
                                  '—'
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Fin disponible
                              </span>

                              <strong>
                                {
                                  periodDiscovery
                                    .available_range
                                    .end ??
                                  '—'
                                }
                              </strong>
                            </div>
                          </div>

                          <div className="source-path">
                            <span>
                              Reporte seleccionado
                            </span>

                            <strong>
                              {
                                selectedReport.name
                              }
                            </strong>
                          </div>

                          <div className="sbs-period-summary">
                            <span>
                              Recursos históricos
                              publicados
                            </span>

                            <strong>
                              {
                                periodDiscovery
                                  .period_count
                              }
                            </strong>
                          </div>

                          <div className="sbs-period-grid">
                            <label className="dataset-select-label">
                              Periodo inicial

                              <select
                                value={
                                  startPeriod
                                }
                                disabled={
                                  processing
                                }
                                onChange={
                                  (
                                    event,
                                  ) =>
                                    changeStartPeriod(
                                      event
                                        .target
                                        .value,
                                    )
                                }
                              >
                                {
                                  validStartPeriods
                                    .map(
                                      (
                                        period,
                                      ) => (
                                        <option
                                          key={
                                            period.period
                                          }
                                          value={
                                            period.period
                                          }
                                        >
                                          {
                                            period.period
                                          }
                                          {' · '}
                                          {
                                            period.month_name
                                          }
                                        </option>
                                      ),
                                    )
                                }
                              </select>
                            </label>

                            <div className="date-arrow">
                              →
                            </div>

                            <label className="dataset-select-label">
                              Periodo final

                              <select
                                value={
                                  endPeriod
                                }
                                disabled={
                                  processing
                                }
                                onChange={
                                  (
                                    event,
                                  ) =>
                                    changeEndPeriod(
                                      event
                                        .target
                                        .value,
                                    )
                                }
                              >
                                {
                                  validEndPeriods
                                    .map(
                                      (
                                        period,
                                      ) => (
                                        <option
                                          key={
                                            period.period
                                          }
                                          value={
                                            period.period
                                          }
                                        >
                                          {
                                            period.period
                                          }
                                          {' · '}
                                          {
                                            period.month_name
                                          }
                                        </option>
                                      ),
                                    )
                                }
                              </select>
                            </label>
                          </div>

                          <div className="sbs-selection-info">
                            <span>
                              Recursos publicados dentro del rango
                            </span>

                            <strong>
                              {
                                selectedPublishedPeriods.length
                              }
                            </strong>
                          </div>

                          <p className="helper sbs-period-helper">
                            Al seleccionar un
                            reporte se utiliza
                            únicamente el último
                            periodo disponible.
                            Amplía el rango si
                            necesitas más meses.
                          </p>
                        </>
                      )
                    : null
              }
            </div>
          )
        }

        {
          selectedReport &&
          periodDiscovery &&
          startPeriod &&
          endPeriod && (
            <div className="navigator-block">
              <div className="step-heading">
                <span className="step-number">
                  3
                </span>

                <div>
                  <strong>
                    Procesar y aplanar
                  </strong>

                  <span>
                    Descarga los XLS oficiales
                    del rango seleccionado,
                    los interpreta y genera
                    el Excel final.
                  </span>
                </div>
              </div>

              <div className="sbs-process-summary">
                <div>
                  <span>
                    Reporte
                  </span>

                  <strong>
                    {
                      selectedReport.name
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Rango solicitado
                  </span>

                  <strong>
                    {
                      startPeriod
                    }
                    {' → '}
                    {
                      endPeriod
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Recursos publicados
                  </span>

                  <strong>
                    {
                      selectedPublishedPeriods
                        .length
                    }
                  </strong>
                </div>
              </div>

              {
                selectedPublishedPeriods
                  .length > 24 && (
                  <div className="sbs-range-warning">
                    Estás solicitando un
                    rango amplio. El proceso
                    descargará y analizará
                    muchos archivos XLS y
                    puede tardar más.
                  </div>
                )
              }

              <button
                type="button"
                className="sbs-process-button"
                disabled={
                  processing ||
                  selectedPublishedPeriods
                    .length === 0
                }
                onClick={
                  () => {
                    void processData()
                  }
                }
              >
                {
                  processing
                    ? (
                        <>
                          <span className="spinner small" />

                          Procesando datos SBS...
                        </>
                      )
                    : (
                        'Procesar y aplanar datos'
                      )
                }
              </button>
            </div>
          )
        }

        {
          processResult && (
            <div className="navigator-block sbs-result-block">
              <div className="step-heading">
                <span className="step-number success">
                  ✓
                </span>

                <div>
                  <strong>
                    Procesamiento completado
                  </strong>

                  <span>
                    El backend terminó la
                    descarga, interpretación,
                    aplanado y validación.
                  </span>
                </div>
              </div>

              <div className="sbs-validation-row">
                <span>
                  Estado de validación
                </span>

                <strong
                  className={
                    processResult
                      .validation
                      .status === 'OK'
                      ? 'sbs-status-ok'
                      : 'sbs-status-error'
                  }
                >
                  {
                    processResult
                      .validation
                      .status
                  }
                </strong>
              </div>

              <div className="sbs-result-grid">
                <div className="sbs-result-card">
                  <span>
                    Recursos XLS procesados
                  </span>

                  <strong>
                    {
                      processResult
                        .resource_count
                    }
                  </strong>
                </div>

                <div className="sbs-result-card">
                  <span>
                    Reportes interpretados
                  </span>

                  <strong>
                    {
                      processResult
                        .report_count
                    }
                  </strong>
                </div>

                <div className="sbs-result-card">
                  <span>
                    Observaciones obtenidas
                  </span>

                  <strong>
                    {
                      processResult
                        .observation_count
                    }
                  </strong>
                </div>

                <div className="sbs-result-card primary">
                  <span>
                    Filas aplanadas
                  </span>

                  <strong>
                    {
                      processResult
                        .flattened_rows
                    }
                  </strong>
                </div>

                <div className="sbs-result-card">
                  <span>
                    Valores ausentes
                  </span>

                  <strong>
                    {
                      processResult
                        .validation
                        .missing_values
                    }
                  </strong>
                </div>

                <div className="sbs-result-card">
                  <span>
                    Periodos no publicados
                  </span>

                  <strong>
                    {
                      processResult
                        .missing_periods
                        .length
                    }
                  </strong>
                </div>
              </div>

              {
                processResult
                  .missing_periods
                  .length > 0 && (
                  <div className="sbs-missing-periods">
                    <strong>
                      Periodos no publicados:
                    </strong>

                    <span>
                      {
                        processResult
                          .missing_periods
                          .join(', ')
                      }
                    </span>
                  </div>
                )
              }

              <div className="sbs-flattened-explanation">
                <strong>
                  Resultado aplanado
                </strong>

                <p>
                  Se generaron{' '}
                  <b>
                    {
                      processResult
                        .flattened_rows
                    }
                  </b>
                  {' '}filas en formato largo.
                  El archivo Excel contiene
                  las hojas ORIGINAL_SBS,
                  APLANADO, METADATOS y
                  VALIDACION.
                </p>
              </div>

              <button
                type="button"
                className="sbs-download-button"
                disabled={
                  downloading
                }
                onClick={
                  () => {
                    void downloadExcel()
                  }
                }
              >
                {
                  downloading
                    ? 'Descargando Excel...'
                    : 'Descargar Excel aplanado'
                }
              </button>
            </div>
          )
        }
      </section>
    </main>
  )
}

export default SBSView