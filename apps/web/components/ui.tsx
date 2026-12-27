import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import { stateLabel, stateTone, type Tone } from "../lib/states";
import type { ProposalState } from "../types";
import { Icon, type IconName } from "./icons";

const BUTTONS = {
  primary: "bg-blue border-blue text-white hover:bg-blue-dark hover:border-blue-dark",
  secondary: "bg-white border-field text-ink hover:bg-hover",
  danger: "bg-white border-field text-red hover:bg-red-tint hover:border-red",
  quiet: "bg-transparent border-transparent text-blue hover:text-blue-dark hover:bg-blue-tint",
};
const SIZES = { sm: "h-10 px-3 text-sm", md: "h-11 px-4 text-base", lg: "h-[52px] px-6 text-lg" };

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: keyof typeof BUTTONS;
  size?: keyof typeof SIZES;
  icon?: IconName;
  /** Shown instead of the label while the action runs. Also disables the button. */
  busy?: string | false;
}

export function Button({ look = "secondary", size = "md", icon, busy, className = "", children, disabled, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || Boolean(busy)}
      className={`inline-flex items-center justify-center gap-2 rounded border font-semibold whitespace-nowrap transition-colors duration-150 disabled:opacity-55 disabled:pointer-events-none ${BUTTONS[look]} ${SIZES[size]} ${className}`}
    >
      {icon && <Icon name={icon} className="size-[18px]" />}
      {busy || children}
    </button>
  );
}

/** A white work area. Never put one inside another. */
export function Panel({ children, className = "", ...rest }: { children: ReactNode; className?: string; "aria-labelledby"?: string; "aria-label"?: string }) {
  return (
    <section {...rest} className={`bg-white border border-line rounded-lg shadow-panel min-w-0 ${className}`}>
      {children}
    </section>
  );
}

/** 16px on phones, because iOS zooms the page into a field with smaller text. */
const CONTROL =
  "w-full min-w-0 rounded border border-field bg-white text-[16px] sm:text-base text-ink transition-colors duration-150 hover:border-mute disabled:bg-hover disabled:text-mute aria-[invalid=true]:border-red";

export function Input({ className = "", ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...rest} className={`${CONTROL} h-11 px-3.5 ${className}`} />;
}

export function Textarea({ className = "", ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...rest} className={`${CONTROL} px-3.5 py-2.5 resize-y ${className}`} />;
}

export function Select({ className = "", children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className={`relative block min-w-0 ${className}`}>
      <select {...rest} className={`${CONTROL} h-11 pl-3.5 pr-9 appearance-none truncate cursor-pointer`}>
        {children}
      </select>
      <Icon name="down" className="size-5 absolute right-2.5 top-3 text-mute pointer-events-none" />
    </span>
  );
}

/** A visible label, the control, and help or an error under it. The control needs id={id}. */
export function Field({ id, label, help, error, children, className = "" }: { id: string; label: ReactNode; help?: ReactNode; error?: string | null; children: ReactNode; className?: string }) {
  return (
    <div className={`min-w-0 ${className}`}>
      <label htmlFor={id} className="block mb-1.5 font-medium text-ink">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-help`} role="alert" className="mt-1.5 text-sm text-red">{error}</p>
      ) : (
        help && <p id={`${id}-help`} className="mt-1.5 text-sm text-mute">{help}</p>
      )}
    </div>
  );
}

const TONES: Record<Tone, string> = {
  neutral: "bg-hover text-body",
  good: "bg-green-tint text-green",
  waiting: "bg-amber-tint text-amber",
  bad: "bg-red-tint text-red",
  active: "bg-blue-tint text-blue-dark",
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-sm px-2 py-0.5 text-sm font-medium whitespace-nowrap ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function StateBadge({ state }: { state: ProposalState }) {
  return <Badge tone={stateTone(state)}>{stateLabel(state)}</Badge>;
}

const NOTICES = {
  info: ["info", "bg-blue-tint border-blue-line text-ink", "text-blue"],
  good: ["passed", "bg-green-tint border-green-line text-ink", "text-green"],
  waiting: ["alert", "bg-amber-tint border-amber-line text-ink", "text-amber-icon"],
  bad: ["alert", "bg-red-tint border-red-line text-ink", "text-red"],
} as const;

/** A message in the page. Say what happened and what to do next. */
export function Notice({ tone = "info", children, action, className = "" }: { tone?: keyof typeof NOTICES; children: ReactNode; action?: ReactNode; className?: string }) {
  const [icon, box, color] = NOTICES[tone];
  return (
    <div role={tone === "bad" ? "alert" : "status"} className={`flex flex-wrap items-center gap-x-4 gap-y-3 rounded border px-4 py-3 ${box} ${className}`}>
      <div className="flex items-start gap-3 flex-1 basis-64 min-w-0">
        <Icon name={icon} className={`size-5 mt-px ${color}`} />
        <div className="min-w-0 break-words">{children}</div>
      </div>
      {action}
    </div>
  );
}

/** What this place is for, when nothing is in it yet. */
export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="px-6 py-12 text-center">
      <p className="text-lg font-semibold">{title}</p>
      {children && <p className="mt-1 mx-auto max-w-[52ch] text-mute">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Skeleton({ className = "h-5 w-40" }: { className?: string }) {
  return <span aria-hidden="true" className={`block rounded-sm bg-line animate-pulse ${className}`} />;
}

/** Table cells. Put the table in a div with `overflow-x-auto` only when it can't fit a phone. */
export const TH = "text-left align-bottom py-2.5 pl-0 pr-4 text-sm font-medium text-mute";
export const TD = "align-top py-3.5 pl-0 pr-4 border-t border-line text-body";
