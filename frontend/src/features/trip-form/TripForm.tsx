import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowUpDown, Loader2, Navigation, Weight } from "lucide-react";
import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import type { AnalyzeRequest, CheckpointInterval, LocationInput } from "../../api/types";
import { defaultNextFullHour, toLocalDateTimeInputValue } from "../../lib/format";
import { PlaceInput } from "./PlaceInput";

const STORAGE_KEY = "wtr-last-trip-form";

const locationSchema = z.object({
  label: z.string(),
  lat: z.number().min(-90).max(90),
  lon: z.number().min(-180).max(180),
});

const formSchema = z
  .object({
    origin: locationSchema.nullable(),
    destination: locationSchema.nullable(),
    departureLocal: z.string().min(1, "Choose a departure date and time."),
    loadWeightLb: z
      .number({ invalid_type_error: "Enter a valid load weight." })
      .int("Use whole pounds.")
      .min(1, "Must be at least 1 lb.")
      .max(80_000, "Max legal gross weight is 80,000 lb."),
    interval: z.union([z.literal("auto"), z.literal(10), z.literal(25), z.literal(50)]),
  })
  .superRefine((data, ctx) => {
    if (data.origin === null) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: "Select an origin from the suggestions.",
        path: ["origin"],
      });
    }
    if (data.destination === null) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: "Select a destination from the suggestions.",
        path: ["destination"],
      });
    }
    if (data.origin && data.destination) {
      const dlat = Math.abs(data.origin.lat - data.destination.lat);
      const dlon = Math.abs(data.origin.lon - data.destination.lon);
      if (dlat <= 0.02 && dlon <= 0.02) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: "Origin and destination must be different locations.",
          path: ["destination"],
        });
      }
    }
  });

type FormValues = z.infer<typeof formSchema>;

const PRESETS = [10_000, 30_000, 42_000, 80_000];
const INTERVALS: CheckpointInterval[] = ["auto", 10, 25, 50];

interface TripFormProps {
  isLoading: boolean;
  onSubmit: (req: AnalyzeRequest) => void;
  externalExample?: {
    origin: LocationInput;
    destination: LocationInput;
    loadWeightLb: number;
  } | null;
}

function loadInitialValues(): FormValues {
  const defaultDep = toLocalDateTimeInputValue(defaultNextFullHour());
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<FormValues>;
      return {
        origin: parsed.origin ?? null,
        destination: parsed.destination ?? null,
        departureLocal: defaultDep,
        loadWeightLb: parsed.loadWeightLb ?? 42_000,
        interval: parsed.interval ?? "auto",
      };
    }
  } catch {
    // Ignore storage errors
  }
  return {
    origin: null,
    destination: null,
    departureLocal: defaultDep,
    loadWeightLb: 42_000,
    interval: "auto",
  };
}

export function TripForm({ isLoading, onSubmit, externalExample }: TripFormProps) {
  const {
    control,
    register,
    handleSubmit,
    setValue,
    watch,
    getValues,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: loadInitialValues(),
  });

  const currentLoad = watch("loadWeightLb");
  const currentInterval = watch("interval");

  useEffect(() => {
    if (!externalExample) return;
    setValue("origin", externalExample.origin, { shouldValidate: true });
    setValue("destination", externalExample.destination, { shouldValidate: true });
    setValue("loadWeightLb", externalExample.loadWeightLb, { shouldValidate: true });
    setValue("departureLocal", toLocalDateTimeInputValue(defaultNextFullHour()));
  }, [externalExample, setValue]);

  const minDate = toLocalDateTimeInputValue(new Date());
  const maxDateObj = new Date();
  maxDateObj.setDate(maxDateObj.getDate() + 7);
  const maxDate = toLocalDateTimeInputValue(maxDateObj);

  function handleSwap() {
    const origin = getValues("origin");
    const destination = getValues("destination");
    setValue("origin", destination, { shouldValidate: true });
    setValue("destination", origin, { shouldValidate: true });
  }

  function submitValid(values: FormValues) {
    if (!values.origin || !values.destination) return;
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          origin: values.origin,
          destination: values.destination,
          loadWeightLb: values.loadWeightLb,
          interval: values.interval,
        }),
      );
    } catch {
      // Ignore storage errors
    }

    const depDate = new Date(values.departureLocal);
    const iso = Number.isNaN(depDate.getTime())
      ? defaultNextFullHour().toISOString()
      : depDate.toISOString();

    onSubmit({
      origin: values.origin,
      destination: values.destination,
      departure_time: iso,
      load_weight_lb: values.loadWeightLb,
      checkpoint_interval_mi: values.interval,
    });
  }

  return (
    <form onSubmit={handleSubmit(submitValid)} className="space-y-3" noValidate>
      <div className="relative space-y-2.5">
        <Controller
          name="origin"
          control={control}
          render={({ field }) => (
            <PlaceInput
              label="Origin"
              placeholder="e.g. Chicago, Illinois"
              value={field.value}
              onChange={field.onChange}
              error={errors.origin?.message}
            />
          )}
        />

        <div className="flex justify-end -my-1">
          <button
            type="button"
            onClick={handleSwap}
            title="Swap origin and destination"
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-200"
          >
            <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
            Swap
          </button>
        </div>

        <Controller
          name="destination"
          control={control}
          render={({ field }) => (
            <PlaceInput
              label="Destination"
              placeholder="e.g. Denver, Colorado"
              value={field.value}
              onChange={field.onChange}
              error={errors.destination?.message}
            />
          )}
        />
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        <div>
          <label
            htmlFor="departure-local"
            className="mb-1 block text-xs font-semibold text-slate-700"
          >
            Departure
          </label>
          <input
            id="departure-local"
            type="datetime-local"
            min={minDate}
            max={maxDate}
            {...register("departureLocal")}
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
          />
          {errors.departureLocal && (
            <p className="mt-1 text-xs text-red-600">{errors.departureLocal.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="load-weight"
            className="mb-1 block text-xs font-semibold text-slate-700"
          >
            Load weight (lb)
          </label>
          <div className="relative">
            <Weight
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="load-weight"
              type="number"
              min={1}
              max={80000}
              step={500}
              {...register("loadWeightLb", { valueAsNumber: true })}
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-8 pr-8 text-xs text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
            />
            <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] font-medium text-slate-400">
              lb
            </span>
          </div>
          {errors.loadWeightLb && (
            <p className="mt-1 text-xs text-red-600">{errors.loadWeightLb.message}</p>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] font-medium text-slate-500">Presets:</span>
        {PRESETS.map((wt) => (
          <button
            key={wt}
            type="button"
            onClick={() => setValue("loadWeightLb", wt, { shouldValidate: true })}
            className={`rounded-md border px-2 py-0.5 text-[11px] font-medium transition ${
              currentLoad === wt
                ? "border-blue-500 bg-blue-50 text-blue-700"
                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {wt / 1000}k
          </button>
        ))}
      </div>

      <div>
        <span className="mb-1 block text-xs font-semibold text-slate-700">
          Checkpoint interval (mi)
        </span>
        <div className="grid grid-cols-4 gap-1 rounded-lg bg-slate-100 p-1">
          {INTERVALS.map((val) => (
            <button
              key={String(val)}
              type="button"
              onClick={() => setValue("interval", val)}
              className={`rounded-md py-1 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-blue-200 ${
                currentInterval === val
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {val === "auto" ? "Auto" : `${val} mi`}
            </button>
          ))}
        </div>
      </div>

      <button
        type="submit"
        disabled={isLoading}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-1 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isLoading ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          <Navigation className="h-4 w-4" aria-hidden="true" />
        )}
        {isLoading ? "Analyzing routes..." : "Analyze route"}
      </button>
    </form>
  );
}
