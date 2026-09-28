import { useState } from 'react'
import type { FormEvent } from 'react'

import './App.css'
import SBSView from './SBSView'

type ActiveSource =
  | 'BCRP'
  | 'SBS'

type FrequencyOption = {
  key: string
  label: string
  url: string
  is_current: boolean
}

type FrequencyResponse = {
  source: string
  source_url: string
  current_frequency: string
  frequencies: FrequencyOption[]
}

type DatasetOption = {
  name: string
  series_count: number
  url: string
  frequency: string
}

type DatasetDiscoveryResponse = {
  source: string
  source_url: string
  category_name: string
  frequency: string
  category_series_count: number | null
  dataset_count: number
  datasets: DatasetOption[]
}

type BCRPSeries = {
  code: string
  name: string
  start_period: string
  end_period: string
  api_start_period: string
  api_end_period: string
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
  selected_series_codes: string[]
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

type FrequencyKey =
  | 'diaria'
  | 'mensual'
  | 'trimestral'
  | 'anual'

type SelectedRange = {
  start: string
  end: string
}

type PeriodFieldProps = {
  frequency: string
  value: string
  min: string
  max: string
  disabled: boolean
  onChange: (value: string) => void
}

const API_BASE_URL =
  'http://127.0.0.1:8000'

const SUPPORTED_FREQUENCIES:
  FrequencyKey[] = [
    'diaria',
    'mensual',
    'trimestral',
    'anual',
  ]

function normalizeUrl(
  value: string,
): string {
  return value
    .trim()
    .replace(/\/+$/, '')
}

function isSupportedFrequency(
  frequency: string,
): boolean {
  return SUPPORTED_FREQUENCIES.includes(
    frequency as FrequencyKey,
  )
}

function apiPeriodToInput(
  period: string | null,
  frequency: string,
): string {
  if (!period) {
    return ''
  }

  if (frequency === 'diaria') {
    const [
      year,
      month,
      day,
    ] = period.split('-')

    if (
      !year ||
      !month ||
      !day
    ) {
      return period
    }

    return (
      `${year}-` +
      `${String(
        Number(month),
      ).padStart(2, '0')}-` +
      `${String(
        Number(day),
      ).padStart(2, '0')}`
    )
  }

  if (frequency === 'mensual') {
    const [
      year,
      month,
    ] = period.split('-')

    if (
      !year ||
      !month
    ) {
      return period
    }

    return (
      `${year}-` +
      String(
        Number(month),
      ).padStart(2, '0')
    )
  }

  if (
    frequency ===
    'trimestral'
  ) {
    const [
      year,
      quarter,
    ] = period.split('-')

    if (
      !year ||
      !quarter
    ) {
      return period
    }

    return (
      `${year}-` +
      `${Number(quarter)}`
    )
  }

  return period
}

function inputPeriodToApi(
  value: string,
  frequency: string,
): string {
  if (frequency === 'diaria') {
    const [
      year,
      month,
      day,
    ] = value.split('-')

    return (
      `${year}-` +
      `${Number(month)}-` +
      `${Number(day)}`
    )
  }

  if (frequency === 'mensual') {
    const [
      year,
      month,
    ] = value.split('-')

    return (
      `${year}-` +
      `${Number(month)}`
    )
  }

  if (
    frequency ===
    'trimestral'
  ) {
    const [
      year,
      quarter,
    ] = value.split('-')

    return (
      `${year}-` +
      `${Number(quarter)}`
    )
  }

  return value
}

function periodSortValue(
  value: string,
  frequency: string,
): number {
  if (!value) {
    return Number.NaN
  }

  if (frequency === 'diaria') {
    const [
      yearText,
      monthText,
      dayText,
    ] = value.split('-')

    const year =
      Number(yearText)

    const month =
      Number(monthText)

    const day =
      Number(dayText)

    if (
      !Number.isInteger(year) ||
      !Number.isInteger(month) ||
      !Number.isInteger(day) ||
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > 31
    ) {
      return Number.NaN
    }

    return Date.UTC(
      year,
      month - 1,
      day,
    )
  }

  if (
    frequency ===
    'mensual'
  ) {
    const [
      yearText,
      monthText,
    ] = value.split('-')

    const year =
      Number(yearText)

    const month =
      Number(monthText)

    if (
      !Number.isInteger(year) ||
      !Number.isInteger(month) ||
      month < 1 ||
      month > 12
    ) {
      return Number.NaN
    }

    return (
      year * 12 +
      (month - 1)
    )
  }

  if (
    frequency ===
    'trimestral'
  ) {
    const [
      yearText,
      quarterText,
    ] = value.split('-')

    const year =
      Number(yearText)

    const quarter =
      Number(quarterText)

    if (
      !Number.isInteger(year) ||
      !Number.isInteger(
        quarter,
      ) ||
      quarter < 1 ||
      quarter > 4
    ) {
      return Number.NaN
    }

    return (
      year * 4 +
      (quarter - 1)
    )
  }

  if (frequency === 'anual') {
    const year =
      Number(value)

    if (
      !Number.isInteger(year)
    ) {
      return Number.NaN
    }

    return year
  }

  return Number.NaN
}

function comparePeriods(
  left: string,
  right: string,
  frequency: string,
): number {
  const leftValue =
    periodSortValue(
      left,
      frequency,
    )

  const rightValue =
    periodSortValue(
      right,
      frequency,
    )

  if (
    Number.isNaN(
      leftValue,
    ) ||
    Number.isNaN(
      rightValue,
    )
  ) {
    return 0
  }

  return (
    leftValue -
    rightValue
  )
}

function isValidPeriodInput(
  value: string,
  frequency: string,
): boolean {
  if (!value) {
    return false
  }

  if (frequency === 'diaria') {
    if (
      !/^\d{4}-\d{2}-\d{2}$/
        .test(value)
    ) {
      return false
    }

    const [
      year,
      month,
      day,
    ] = value
      .split('-')
      .map(Number)

    const candidate =
      new Date(
        Date.UTC(
          year,
          month - 1,
          day,
        ),
      )

    return (
      candidate
        .getUTCFullYear()
      === year &&
      candidate
        .getUTCMonth()
      === month - 1 &&
      candidate
        .getUTCDate()
      === day
    )
  }

  if (
    frequency ===
    'mensual'
  ) {
    const match =
      value.match(
        /^(\d{4})-(\d{2})$/,
      )

    if (!match) {
      return false
    }

    const month =
      Number(match[2])

    return (
      month >= 1 &&
      month <= 12
    )
  }

  if (
    frequency ===
    'trimestral'
  ) {
    return (
      /^\d{4}-[1-4]$/
        .test(value)
    )
  }

  if (frequency === 'anual') {
    return (
      /^\d{4}$/
        .test(value)
    )
  }

  return false
}

function formatPeriodForDisplay(
  value: string,
  frequency: string,
): string {
  if (!value) {
    return '—'
  }

  if (
    frequency ===
    'trimestral'
  ) {
    const [
      year,
      quarter,
    ] = value.split('-')

    return (
      `${year} ` +
      `T${quarter}`
    )
  }

  return value
}

function getRangeSelectionLabel(
  frequency: string,
): string {
  if (frequency === 'diaria') {
    return 'Seleccionar días'
  }

  if (
    frequency ===
    'mensual'
  ) {
    return 'Seleccionar meses'
  }

  if (
    frequency ===
    'trimestral'
  ) {
    return (
      'Seleccionar trimestres'
    )
  }

  return 'Seleccionar años'
}

function getSelectedRange(
  dataset: AnalyzeResponse,
  selectedCodes: string[],
): SelectedRange {
  const selectedSeries =
    dataset.series.filter(
      (series) =>
        selectedCodes.includes(
          series.code,
        ),
    )

  if (
    selectedSeries.length ===
    0
  ) {
    return {
      start: '',
      end: '',
    }
  }

  const starts =
    selectedSeries.map(
      (series) =>
        apiPeriodToInput(
          series
            .api_start_period,
          dataset.frequency,
        ),
    )

  const ends =
    selectedSeries.map(
      (series) =>
        apiPeriodToInput(
          series
            .api_end_period,
          dataset.frequency,
        ),
    )

  return {
    start: starts.reduce(
      (
        minimum,
        current,
      ) =>
        comparePeriods(
          current,
          minimum,
          dataset.frequency,
        ) < 0
          ? current
          : minimum,
    ),
    end: ends.reduce(
      (
        maximum,
        current,
      ) =>
        comparePeriods(
          current,
          maximum,
          dataset.frequency,
        ) > 0
          ? current
          : maximum,
    ),
  }
}

function QuarterPeriodField({
  value,
  min,
  max,
  disabled,
  onChange,
}: Omit<
  PeriodFieldProps,
  'frequency'
>) {
  const [
    year = '',
    quarter = '',
  ] = value.split('-')

  const [
    minYear = '',
  ] = min.split('-')

  const [
    maxYear = '',
  ] = max.split('-')

  const updateYear = (
    nextYear: string,
  ) => {
    if (!nextYear) {
      onChange('')
      return
    }

    const resolvedQuarter =
      quarter || '1'

    let candidate =
      `${nextYear}-` +
      `${resolvedQuarter}`

    if (
      min &&
      comparePeriods(
        candidate,
        min,
        'trimestral',
      ) < 0
    ) {
      candidate = min
    }

    if (
      max &&
      comparePeriods(
        candidate,
        max,
        'trimestral',
      ) > 0
    ) {
      candidate = max
    }

    onChange(candidate)
  }

  const updateQuarter = (
    nextQuarter: string,
  ) => {
    if (!year) {
      return
    }

    const candidate =
      `${year}-` +
      `${nextQuarter}`

    if (
      min &&
      comparePeriods(
        candidate,
        min,
        'trimestral',
      ) < 0
    ) {
      return
    }

    if (
      max &&
      comparePeriods(
        candidate,
        max,
        'trimestral',
      ) > 0
    ) {
      return
    }

    onChange(candidate)
  }

  const quarterIsOutsideRange =
    (
      candidateQuarter:
        number,
    ): boolean => {
      if (!year) {
        return false
      }

      const candidate =
        `${year}-` +
        `${candidateQuarter}`

      const belowMinimum =
        min !== '' &&
        comparePeriods(
          candidate,
          min,
          'trimestral',
        ) < 0

      const aboveMaximum =
        max !== '' &&
        comparePeriods(
          candidate,
          max,
          'trimestral',
        ) > 0

      return (
        belowMinimum ||
        aboveMaximum
      )
    }

  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns:
          'minmax(0, 1fr) 120px',
        gap: '8px',
      }}
    >
      <input
        type="number"
        step="1"
        min={
          minYear ||
          undefined
        }
        max={
          maxYear ||
          undefined
        }
        value={year}
        onChange={(
          event,
        ) =>
          updateYear(
            event.target.value,
          )
        }
        disabled={disabled}
        placeholder="Año"
      />

      <select
        value={quarter}
        onChange={(
          event,
        ) =>
          updateQuarter(
            event.target.value,
          )
        }
        disabled={
          disabled ||
          !year
        }
        style={{
          height: '44px',
          padding:
            '0 12px',
          border:
            '1px solid #cbd5e1',
          borderRadius:
            '9px',
          background:
            disabled
              ? '#e2e8f0'
              : 'white',
          color:
            '#26334a',
          font: 'inherit',
        }}
      >
        {[
          1,
          2,
          3,
          4,
        ].map(
          (item) => (
            <option
              key={item}
              value={
                String(item)
              }
              disabled={
                quarterIsOutsideRange(
                  item,
                )
              }
            >
              T{item}
            </option>
          ),
        )}
      </select>
    </div>
  )
}

function PeriodField({
  frequency,
  value,
  min,
  max,
  disabled,
  onChange,
}: PeriodFieldProps) {
  if (frequency === 'diaria') {
    return (
      <input
        type="date"
        min={
          min ||
          undefined
        }
        max={
          max ||
          undefined
        }
        value={value}
        onChange={(
          event,
        ) =>
          onChange(
            event.target.value,
          )
        }
        disabled={disabled}
      />
    )
  }

  if (
    frequency ===
    'mensual'
  ) {
    return (
      <input
        type="month"
        min={
          min ||
          undefined
        }
        max={
          max ||
          undefined
        }
        value={value}
        onChange={(
          event,
        ) =>
          onChange(
            event.target.value,
          )
        }
        disabled={disabled}
      />
    )
  }

  if (
    frequency ===
    'trimestral'
  ) {
    return (
      <QuarterPeriodField
        value={value}
        min={min}
        max={max}
        disabled={disabled}
        onChange={onChange}
      />
    )
  }

  return (
    <input
      type="number"
      step="1"
      min={
        min ||
        undefined
      }
      max={
        max ||
        undefined
      }
      value={value}
      onChange={(
        event,
      ) =>
        onChange(
          event.target.value,
        )
      }
      disabled={disabled}
    />
  )
}

async function postJson<T>(
  path: string,
  payload: object,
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
    await response.json()

  if (!response.ok) {
    throw new Error(
      body.detail ??
        'No fue posible completar la operación.',
    )
  }

  return body as T
}

function App() {

    const [
    activeSource,
    setActiveSource,
  ] = useState<
    ActiveSource
  >('BCRP')

  const [
    url,
    setUrl,
  ] = useState(
    'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/tasas-de-interes-m',
  )

  const [
    frequencyDiscovery,
    setFrequencyDiscovery,
  ] =
    useState<
      FrequencyResponse | null
    >(null)

  const [
    datasetDiscovery,
    setDatasetDiscovery,
  ] =
    useState<
      DatasetDiscoveryResponse | null
    >(null)

  const [
    selectedFrequency,
    setSelectedFrequency,
  ] = useState('')

  const [
    selectedDatasetUrl,
    setSelectedDatasetUrl,
  ] = useState('')

  const [
    dataset,
    setDataset,
  ] =
    useState<
      AnalyzeResponse | null
    >(null)

  const [
    selectedSeriesCodes,
    setSelectedSeriesCodes,
  ] =
    useState<
      string[]
    >([])

  const [
    result,
    setResult,
  ] =
    useState<
      ProcessResponse | null
    >(null)

  const [
    rangeMode,
    setRangeMode,
  ] =
    useState<
      RangeMode
    >('full')

  const [
    startPeriod,
    setStartPeriod,
  ] = useState('')

  const [
    endPeriod,
    setEndPeriod,
  ] = useState('')

  const [
    discovering,
    setDiscovering,
  ] = useState(false)

  const [
    loadingDatasets,
    setLoadingDatasets,
  ] = useState(false)

  const [
    analyzing,
    setAnalyzing,
  ] = useState(false)

  const [
    processing,
    setProcessing,
  ] = useState(false)

  const [
    error,
    setError,
  ] = useState('')

  const resetDatasetState =
    () => {
      setDataset(null)
      setResult(null)
      setSelectedSeriesCodes(
        [],
      )
      setStartPeriod('')
      setEndPeriod('')
      setRangeMode(
        'full',
      )
    }

  const analyzeDataset =
    async (
      datasetUrl: string,
    ) => {
      setAnalyzing(true)
      setError('')
      setResult(null)

      try {
        const analyzed =
          await postJson<
            AnalyzeResponse
          >(
            '/api/bcrp/analyze',
            {
              url: datasetUrl,
            },
          )

        const allCodes =
          analyzed
            .series
            .map(
              (series) =>
                series.code,
            )

        setDataset(
          analyzed,
        )

        setSelectedSeriesCodes(
          allCodes,
        )

        setStartPeriod(
          apiPeriodToInput(
            analyzed
              .available_range
              .start,
            analyzed.frequency,
          ),
        )

        setEndPeriod(
          apiPeriodToInput(
            analyzed
              .available_range
              .end,
            analyzed.frequency,
          ),
        )

        setRangeMode(
          'full',
        )

      } catch (err) {
        setDataset(null)

        setSelectedSeriesCodes(
          [],
        )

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
        setAnalyzing(false)
      }
    }

  const loadDatasets =
    async (
      option:
        FrequencyOption,
      preferredUrl?:
        string,
    ) => {
      setLoadingDatasets(
        true,
      )

      setError('')

      setDatasetDiscovery(
        null,
      )

      setSelectedDatasetUrl(
        '',
      )

      resetDatasetState()

      try {
        const discovered =
          await postJson<
            DatasetDiscoveryResponse
          >(
            '/api/bcrp/datasets',
            {
              url:
                option.url,
            },
          )

        setDatasetDiscovery(
          discovered,
        )

        const preferred =
          preferredUrl
            ? normalizeUrl(
                preferredUrl,
              )
            : null

        const matchingDataset =
          preferred
            ? discovered
                .datasets
                .find(
                  (item) =>
                    normalizeUrl(
                      item.url,
                    ) ===
                    preferred,
                )
            : undefined

        const automaticDataset =
          matchingDataset ??
          (
            discovered
              .datasets
              .length === 1
              ? discovered
                  .datasets[
                    0
                  ]
              : undefined
          )

        if (
          automaticDataset
        ) {
          setSelectedDatasetUrl(
            automaticDataset
              .url,
          )

          await analyzeDataset(
            automaticDataset
              .url,
          )
        }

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
        setLoadingDatasets(
          false,
        )
      }
    }

  const discoverSource =
    async (
      event:
        FormEvent,
    ) => {
      event.preventDefault()

      setDiscovering(true)
      setError('')

      setFrequencyDiscovery(
        null,
      )

      setDatasetDiscovery(
        null,
      )

      setSelectedFrequency(
        '',
      )

      setSelectedDatasetUrl(
        '',
      )

      resetDatasetState()

      try {
        const sourceUrl =
          url.trim()

        const discovered =
          await postJson<
            FrequencyResponse
          >(
            '/api/bcrp/frequencies',
            {
              url:
                sourceUrl,
            },
          )

        setFrequencyDiscovery(
          discovered,
        )

        const current =
          discovered
            .frequencies
            .find(
              (item) =>
                item
                  .is_current &&
                isSupportedFrequency(
                  item.key,
                ),
            )

        const firstSupported =
          discovered
            .frequencies
            .find(
              (item) =>
                isSupportedFrequency(
                  item.key,
                ),
            )

        const initial =
          current ??
          firstSupported

        if (!initial) {
          throw new Error(
            'El recurso no contiene una frecuencia compatible. Actualmente se soportan diaria, mensual, trimestral y anual.',
          )
        }

        setSelectedFrequency(
          initial.key,
        )

        await loadDatasets(
          initial,
          initial.key ===
          discovered
            .current_frequency
            ? sourceUrl
            : undefined,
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
        setDiscovering(
          false,
        )
      }
    }

  const changeFrequency =
    async (
      option:
        FrequencyOption,
    ) => {
      if (
        !isSupportedFrequency(
          option.key,
        )
      ) {
        return
      }

      if (
        option.key ===
        selectedFrequency
      ) {
        return
      }

      setSelectedFrequency(
        option.key,
      )

      const preferredUrl =
        frequencyDiscovery &&
        option.key ===
        frequencyDiscovery
          .current_frequency
          ? url.trim()
          : undefined

      await loadDatasets(
        option,
        preferredUrl,
      )
    }

  const changeDataset =
    async (
      datasetUrl:
        string,
    ) => {
      setSelectedDatasetUrl(
        datasetUrl,
      )

      resetDatasetState()

      if (!datasetUrl) {
        return
      }

      await analyzeDataset(
        datasetUrl,
      )
    }

  const updateSeriesSelection =
    (
      nextCodes:
        string[],
    ) => {
      if (!dataset) {
        return
      }

      setSelectedSeriesCodes(
        nextCodes,
      )

      setResult(null)
      setError('')

      if (
        nextCodes.length ===
        0
      ) {
        setStartPeriod('')
        setEndPeriod('')
        return
      }

      const nextRange =
        getSelectedRange(
          dataset,
          nextCodes,
        )

      setStartPeriod(
        (current) => {
          if (
            !current ||
            comparePeriods(
              current,
              nextRange.start,
              dataset.frequency,
            ) < 0 ||
            comparePeriods(
              current,
              nextRange.end,
              dataset.frequency,
            ) > 0
          ) {
            return (
              nextRange.start
            )
          }

          return current
        },
      )

      setEndPeriod(
        (current) => {
          if (
            !current ||
            comparePeriods(
              current,
              nextRange.start,
              dataset.frequency,
            ) < 0 ||
            comparePeriods(
              current,
              nextRange.end,
              dataset.frequency,
            ) > 0
          ) {
            return (
              nextRange.end
            )
          }

          return current
        },
      )
    }

  const allSeriesSelected =
    dataset !== null &&
    dataset
      .series.length >
      0 &&
    selectedSeriesCodes
      .length ===
      dataset
        .series.length

  const toggleAllSeries =
    () => {
      if (!dataset) {
        return
      }

      if (
        allSeriesSelected
      ) {
        updateSeriesSelection(
          [],
        )
        return
      }

      updateSeriesSelection(
        dataset
          .series
          .map(
            (series) =>
              series.code,
          ),
      )
    }

  const toggleSeries =
    (
      code: string,
    ) => {
      const isSelected =
        selectedSeriesCodes
          .includes(code)

      const nextCodes =
        isSelected
          ? selectedSeriesCodes
              .filter(
                (item) =>
                  item !==
                  code,
              )
          : [
              ...selectedSeriesCodes,
              code,
            ]

      updateSeriesSelection(
        nextCodes,
      )
    }

  const selectedRange =
    dataset
      ? getSelectedRange(
          dataset,
          selectedSeriesCodes,
        )
      : {
          start: '',
          end: '',
        }

  const displaySelectedPeriod =
    (
      value:
        string,
    ) => {
      if (
        !dataset ||
        !value
      ) {
        return '—'
      }

      return (
        formatPeriodForDisplay(
          value,
          dataset.frequency,
        )
      )
    }

  const changeRangeMode =
    (
      mode:
        RangeMode,
    ) => {
      setRangeMode(
        mode,
      )

      setResult(null)
      setError('')

      if (
        mode ===
          'custom' &&
        selectedRange.start &&
        selectedRange.end
      ) {
        setStartPeriod(
          selectedRange.start,
        )

        setEndPeriod(
          selectedRange.end,
        )
      }
    }

  const processDataset =
    async () => {
      if (!dataset) {
        return
      }

      setProcessing(true)
      setError('')
      setResult(null)

      try {
        if (
          selectedSeriesCodes
            .length === 0
        ) {
          throw new Error(
            'Selecciona al menos una serie.',
          )
        }

        if (
          rangeMode ===
            'custom' &&
          (
            !startPeriod ||
            !endPeriod
          )
        ) {
          throw new Error(
            'Selecciona el periodo inicial y final.',
          )
        }

        if (
          rangeMode ===
            'custom' &&
          (
            !isValidPeriodInput(
              startPeriod,
              dataset.frequency,
            ) ||
            !isValidPeriodInput(
              endPeriod,
              dataset.frequency,
            )
          )
        ) {
          throw new Error(
            'El formato del periodo seleccionado no es válido.',
          )
        }

        if (
          rangeMode ===
            'custom' &&
          comparePeriods(
            startPeriod,
            endPeriod,
            dataset.frequency,
          ) > 0
        ) {
          throw new Error(
            'El periodo inicial no puede ser posterior al periodo final.',
          )
        }

        if (
          rangeMode ===
            'custom' &&
          selectedRange.start &&
          comparePeriods(
            startPeriod,
            selectedRange.start,
            dataset.frequency,
          ) < 0
        ) {
          throw new Error(
            `El periodo inicial debe ser igual o posterior a ${displaySelectedPeriod(
              selectedRange.start,
            )}.`,
          )
        }

        if (
          rangeMode ===
            'custom' &&
          selectedRange.end &&
          comparePeriods(
            endPeriod,
            selectedRange.end,
            dataset.frequency,
          ) > 0
        ) {
          throw new Error(
            `El periodo final debe ser igual o anterior a ${displaySelectedPeriod(
              selectedRange.end,
            )}.`,
          )
        }

        const payload =
          rangeMode ===
          'full'
            ? {
                url:
                  dataset
                    .source_url,
                start_period:
                  null,
                end_period:
                  null,
                series_codes:
                  selectedSeriesCodes,
              }
            : {
                url:
                  dataset
                    .source_url,
                start_period:
                  inputPeriodToApi(
                    startPeriod,
                    dataset
                      .frequency,
                  ),
                end_period:
                  inputPeriodToApi(
                    endPeriod,
                    dataset
                      .frequency,
                  ),
                series_codes:
                  selectedSeriesCodes,
              }

        const processed =
          await postJson<
            ProcessResponse
          >(
            '/api/bcrp/process',
            payload,
          )

        setResult(
          processed,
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
        setProcessing(
          false,
        )
      }
    }

  const downloadUrl =
    result
      ? (
          `${API_BASE_URL}` +
          `${result.file.download_url}`
        )
      : ''
  if (
    activeSource ===
    'SBS'
  ) {
    return (
      <SBSView
        onSwitchToBcrp={
          () =>
            setActiveSource(
              'BCRP',
            )
        }
      />
    )
  }



  const selectedFrequencyOption =
    frequencyDiscovery
      ?.frequencies
      .find(
        (item) =>
          item.key ===
          selectedFrequency,
      )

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
            className="source-tab active"
          >
            BCRP
          </button>

          <button
            type="button"
            className="source-tab"
            onClick={
              () =>
                setActiveSource(
                  'SBS',
                )
            }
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
            BCRPData a formato aplanado y listo para usar.
          </h1>

          <p>
            Ingresa una URL de BCRPData. El sistema descubre
            sus frecuencias, datasets, series y periodos antes
            de descargar y aplanar los datos.
          </p>
        </div>

        <form
          className="analyze-card"
          onSubmit={
            discoverSource
          }
        >
          <label htmlFor="url">
            URL BCRP
          </label>

          <div className="input-row">
            <input
              id="url"
              type="url"
              value={url}
              onChange={(
                event,
              ) =>
                setUrl(
                  event
                    .target
                    .value,
                )
              }
              placeholder="https://estadisticas.bcrp.gob.pe/..."
              required
            />

            <button
              type="submit"
              disabled={
                discovering
              }
            >
              {
                discovering
                  ? 'Explorando...'
                  : 'Explorar recurso'
              }
            </button>
          </div>

          <p className="helper">
            Procesamiento habilitado para frecuencias diarias,
            mensuales, trimestrales y anuales.
          </p>
        </form>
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

      {
        frequencyDiscovery && (
          <section className="navigator">
            <div className="navigator-heading">
              <div>
                <span className="eyebrow">
                  DESCUBRIMIENTO BCRP
                </span>

                <h2>
                  Selecciona la fuente exacta que deseas procesar
                </h2>

                <p>
                  Las opciones provienen de la navegación real
                  de BCRPData.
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
                    Frecuencia
                  </strong>

                  <span>
                    Selecciona la periodicidad disponible.
                  </span>
                </div>
              </div>

              <div className="frequency-grid">
                {
                  frequencyDiscovery
                    .frequencies
                    .map(
                      (
                        option,
                      ) => {
                        const supported =
                          isSupportedFrequency(
                            option.key,
                          )

                        const active =
                          selectedFrequency ===
                          option.key

                        return (
                          <button
                            key={
                              option.key
                            }
                            type="button"
                            className={
                              [
                                'frequency-card',
                                active
                                  ? 'active'
                                  : '',
                                !supported
                                  ? 'disabled'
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
                              !supported ||
                              loadingDatasets
                            }
                            onClick={
                              () =>
                                changeFrequency(
                                  option,
                                )
                            }
                          >
                            <span className="frequency-label">
                              {
                                option.label
                              }
                            </span>

                            <span className="frequency-state">
                              {
                                supported
                                  ? (
                                      active
                                        ? 'Seleccionada'
                                        : 'Disponible'
                                    )
                                  : 'Próximamente'
                              }
                            </span>

                            {
                              option.is_current && (
                                <small>
                                  Frecuencia de la URL original
                                </small>
                              )
                            }
                          </button>
                        )
                      },
                    )
                }
              </div>
            </div>

            <div className="navigator-block">
              <div className="step-heading">
                <span className="step-number">
                  2
                </span>

                <div>
                  <strong>
                    Dataset / variante
                  </strong>

                  <span>
                    Elige el conjunto estadístico dentro de la frecuencia.
                  </span>
                </div>
              </div>

              {
                loadingDatasets
                  ? (
                      <div className="inline-loading">
                        <div className="spinner" />

                        <span>
                          Buscando datasets disponibles...
                        </span>
                      </div>
                    )
                  : datasetDiscovery
                    ? (
                        <>
                          <div className="category-summary">
                            <div>
                              <span>
                                Categoría
                              </span>

                              <strong>
                                {
                                  datasetDiscovery
                                    .category_name
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Frecuencia
                              </span>

                              <strong className="capitalize">
                                {
                                  datasetDiscovery
                                    .frequency
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Datasets
                              </span>

                              <strong>
                                {
                                  datasetDiscovery
                                    .dataset_count
                                }
                              </strong>
                            </div>

                            <div>
                              <span>
                                Series de categoría
                              </span>

                              <strong>
                                {
                                  datasetDiscovery
                                    .category_series_count
                                  ?? '—'
                                }
                              </strong>
                            </div>
                          </div>

                          <label className="dataset-select-label">
                            Dataset a procesar

                            <select
                              value={
                                selectedDatasetUrl
                              }
                              onChange={(
                                event,
                              ) =>
                                changeDataset(
                                  event
                                    .target
                                    .value,
                                )
                              }
                              disabled={
                                analyzing
                              }
                            >
                              <option value="">
                                Selecciona un dataset
                              </option>

                              {
                                datasetDiscovery
                                  .datasets
                                  .map(
                                    (
                                      item,
                                    ) => (
                                      <option
                                        key={
                                          item.url
                                        }
                                        value={
                                          item.url
                                        }
                                      >
                                        {
                                          item.name
                                        }
                                        {' — '}
                                        {
                                          item.series_count
                                        }
                                        {' series'}
                                      </option>
                                    ),
                                  )
                              }
                            </select>
                          </label>
                        </>
                      )
                    : (
                        <p className="empty-state">
                          Selecciona una frecuencia para cargar sus datasets.
                        </p>
                      )
              }

              {
                analyzing && (
                  <div className="inline-loading">
                    <div className="spinner" />

                    <span>
                      Analizando las series del dataset seleccionado...
                    </span>
                  </div>
                )
              }
            </div>

            {
              selectedFrequencyOption && (
                <div className="source-path">
                  <span>
                    Frecuencia seleccionada
                  </span>

                  <strong>
                    {
                      selectedFrequencyOption
                        .label
                    }
                  </strong>
                </div>
              )
            }
          </section>
        )
      }

      {
        dataset && (
          <section className="results">
            <div className="section-heading">
              <div>
                <span className="eyebrow">
                  DATASET DETECTADO
                </span>

                <h2>
                  {
                    dataset
                      .dataset_name
                  }
                </h2>
              </div>

              <span className="status">
                Listo para procesar
              </span>
            </div>

            <div className="summary-grid">
              <article className="summary-card">
                <span>
                  Fuente
                </span>

                <strong>
                  {
                    dataset.source
                  }
                </strong>
              </article>

              <article className="summary-card">
                <span>
                  Frecuencia
                </span>

                <strong className="capitalize">
                  {
                    dataset.frequency
                  }
                </strong>
              </article>

              <article className="summary-card">
                <span>
                  Series detectadas
                </span>

                <strong>
                  {
                    dataset
                      .series_count
                  }
                </strong>
              </article>

              <article className="summary-card">
                <span>
                  Periodo general
                </span>

                <strong>
                  {
                    dataset
                      .available_range
                      .start
                      ? formatPeriodForDisplay(
                          apiPeriodToInput(
                            dataset
                              .available_range
                              .start,
                            dataset.frequency,
                          ),
                          dataset.frequency,
                        )
                      : '—'
                  }

                  {' → '}

                  {
                    dataset
                      .available_range
                      .end
                      ? formatPeriodForDisplay(
                          apiPeriodToInput(
                            dataset
                              .available_range
                              .end,
                            dataset.frequency,
                          ),
                          dataset.frequency,
                        )
                      : '—'
                  }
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
                    Puedes procesar una, varias o todas las series.
                  </p>
                </div>

                <span>
                  {
                    dataset
                      .series
                      .length
                  }
                  {' series'}
                </span>
              </div>

              <div className="series-selection-bar">
                <label className="select-all">
                  <input
                    type="checkbox"
                    checked={
                      allSeriesSelected
                    }
                    onChange={
                      toggleAllSeries
                    }
                  />

                  <span>
                    Seleccionar todas
                  </span>
                </label>

                <strong>
                  {
                    selectedSeriesCodes
                      .length
                  }
                  {' de '}
                  {
                    dataset
                      .series
                      .length
                  }
                  {' seleccionadas'}
                </strong>
              </div>

              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th className="checkbox-column">
                        Seleccionar
                      </th>

                      <th>
                        Código
                      </th>

                      <th>
                        Serie
                      </th>

                      <th>
                        Desde
                      </th>

                      <th>
                        Hasta
                      </th>

                      <th>
                        Última actualización
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    {
                      dataset
                        .series
                        .map(
                          (
                            series,
                          ) => (
                            <tr
                              key={
                                series.code
                              }
                            >
                              <td className="checkbox-column">
                                <input
                                  type="checkbox"
                                  checked={
                                    selectedSeriesCodes
                                      .includes(
                                        series.code,
                                      )
                                  }
                                  onChange={
                                    () =>
                                      toggleSeries(
                                        series.code,
                                      )
                                  }
                                />
                              </td>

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
                                  series
                                    .start_period
                                }
                              </td>

                              <td>
                                {
                                  series
                                    .end_period
                                }
                              </td>

                              <td>
                                {
                                  series
                                    .last_update
                                }
                              </td>
                            </tr>
                          ),
                        )
                    }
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
                    Define el periodo
                  </h3>

                  <p>
                    El rango se recalcula automáticamente según
                    las series seleccionadas.
                  </p>
                </div>
              </div>

              <div className="selection-summary">
                <div>
                  <span>
                    Series seleccionadas
                  </span>

                  <strong>
                    {
                      selectedSeriesCodes
                        .length
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Rango disponible
                  </span>

                  <strong>
                    {
                      displaySelectedPeriod(
                        selectedRange.start,
                      )
                    }

                    {' → '}

                    {
                      displaySelectedPeriod(
                        selectedRange.end,
                      )
                    }
                  </strong>
                </div>
              </div>

              <div className="range-options">
                <label
                  className={
                    rangeMode ===
                    'full'
                      ? 'range-option active'
                      : 'range-option'
                  }
                >
                  <input
                    type="radio"
                    name="range-mode"
                    checked={
                      rangeMode ===
                      'full'
                    }
                    onChange={
                      () =>
                        changeRangeMode(
                          'full',
                        )
                    }
                    disabled={
                      selectedSeriesCodes
                        .length === 0
                    }
                  />

                  <div>
                    <strong>
                      Todo el periodo
                    </strong>

                    <span>
                      {
                        displaySelectedPeriod(
                          selectedRange.start,
                        )
                      }

                      {' → '}

                      {
                        displaySelectedPeriod(
                          selectedRange.end,
                        )
                      }
                    </span>
                  </div>
                </label>

                <label
                  className={
                    rangeMode ===
                    'custom'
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
                    onChange={
                      () =>
                        changeRangeMode(
                          'custom',
                        )
                    }
                    disabled={
                      selectedSeriesCodes
                        .length === 0
                    }
                  />

                  <div>
                    <strong>
                      Rango personalizado
                    </strong>

                    <span>
                      {
                        getRangeSelectionLabel(
                          dataset.frequency,
                        )
                      }
                    </span>
                  </div>
                </label>
              </div>

              {
                rangeMode ===
                'custom' && (
                  <div className="date-grid">
                    <label>
                      <span>
                        Periodo inicial
                      </span>

                      <PeriodField
                        frequency={
                          dataset.frequency
                        }
                        value={
                          startPeriod
                        }
                        min={
                          selectedRange.start
                        }
                        max={
                          selectedRange.end
                        }
                        disabled={
                          selectedSeriesCodes
                            .length ===
                          0
                        }
                        onChange={
                          (
                            value,
                          ) => {
                            setStartPeriod(
                              value,
                            )

                            setResult(
                              null,
                            )
                          }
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

                      <PeriodField
                        frequency={
                          dataset.frequency
                        }
                        value={
                          endPeriod
                        }
                        min={
                          selectedRange.start
                        }
                        max={
                          selectedRange.end
                        }
                        disabled={
                          selectedSeriesCodes
                            .length ===
                          0
                        }
                        onChange={
                          (
                            value,
                          ) => {
                            setEndPeriod(
                              value,
                            )

                            setResult(
                              null,
                            )
                          }
                        }
                      />
                    </label>
                  </div>
                )
              }

              <div className="process-actions">
                <div>
                  <strong>
                    Excel de salida
                  </strong>

                  <span>
                    Incluye original BCRP, aplanado, metadatos y
                    validación de las series seleccionadas.
                  </span>
                </div>

                <button
                  type="button"
                  className="process-button"
                  onClick={
                    processDataset
                  }
                  disabled={
                    processing ||
                    selectedSeriesCodes
                      .length ===
                    0
                  }
                >
                  {
                    processing
                      ? 'Procesando...'
                      : selectedSeriesCodes
                          .length ===
                        0
                        ? 'Selecciona una serie'
                        : 'Procesar y aplanar'
                  }
                </button>
              </div>
            </div>

            {
              processing && (
                <div className="processing-box">
                  <div className="spinner" />

                  <div>
                    <strong>
                      Procesando dataset
                    </strong>

                    <span>
                      Consultando la API de BCRP, consolidando
                      series y generando el Excel...
                    </span>
                  </div>
                </div>
              )
            }

            {
              result && (
                <div className="result-panel">
                  <div className="result-heading">
                    <div>
                      <span className="eyebrow">
                        PROCESO COMPLETADO
                      </span>

                      <h3>
                        Archivo generado correctamente
                      </h3>

                      <p>
                        Los datos fueron descargados, aplanados y validados.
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
                          result
                            .period_count
                        }
                      </strong>
                    </article>

                    <article>
                      <span>
                        Series
                      </span>

                      <strong>
                        {
                          result
                            .series_count
                        }
                      </strong>
                    </article>

                    <article>
                      <span>
                        Filas aplanadas
                      </span>

                      <strong>
                        {
                          result
                            .flattened_rows
                        }
                      </strong>
                    </article>

                    <article>
                      <span>
                        Lotes API
                      </span>

                      <strong>
                        {
                          result
                            .batch_count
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
                          result
                            .validation
                            .status ===
                          'OK'
                            ? 'validation-ok'
                            : 'validation-error'
                        }
                      >
                        {
                          result
                            .validation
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
                          result
                            .validation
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
                          result
                            .validation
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
                          result
                            .validation
                            .missing_values
                        }
                      </strong>
                    </div>
                  </div>

                  {
                    result
                      .validation
                      .missing_values >
                    0 && (
                      <div className="warning-box">
                        <strong>
                          Datos ausentes en la fuente
                        </strong>

                        <span>
                          Se encontraron{' '}
                          {
                            result
                              .validation
                              .missing_values
                          }{' '}
                          valores sin dato. No fueron reemplazados
                          ni inventados.
                        </span>
                      </div>
                    )
                  }

                  <div className="download-row">
                    <div>
                      <span>
                        Rango procesado
                      </span>

                      <strong>
                        {
                          formatPeriodForDisplay(
                            apiPeriodToInput(
                              result
                                .range
                                .start,
                              result
                                .frequency,
                            ),
                            result
                              .frequency,
                          )
                        }

                        {' → '}

                        {
                          formatPeriodForDisplay(
                            apiPeriodToInput(
                              result
                                .range
                                .end,
                              result
                                .frequency,
                            ),
                            result
                              .frequency,
                          )
                        }
                      </strong>
                    </div>

                    <a
                      className="download-button"
                      href={
                        downloadUrl
                      }
                    >
                      Descargar Excel
                    </a>
                  </div>
                </div>
              )
            }
          </section>
        )
      }
    </main>
  )
}

export default App


