"use client";

import { AlertDialog } from "@base-ui/react/alert-dialog";
import { Popover } from "@base-ui/react/popover";
import { Select } from "@base-ui/react/select";
import { Check, ChevronDown, Clock3, RotateCcw } from "lucide-react";
import { useState } from "react";
import styles from "./controls.module.css";

type Field = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
};

type Option = { value: string; label: string; detail?: string };

export function WorkbenchReset({ disabled, onConfirm }: {disabled?: boolean; onConfirm: () => void}) {
  return (
    <AlertDialog.Root>
      <AlertDialog.Trigger type="button" disabled={disabled}>
        <RotateCcw aria-hidden="true" /> Reset
      </AlertDialog.Trigger>
      <AlertDialog.Portal>
        <AlertDialog.Backdrop className={styles.backdrop} />
        <AlertDialog.Popup className={styles.dialog}>
          <AlertDialog.Title className={styles.dialogTitle}>Reset this run?</AlertDialog.Title>
          <AlertDialog.Description className={styles.dialogText}>
            This clears the approvals and receipts for this run and restores the original event schedule.
          </AlertDialog.Description>
          <div className={styles.dialogActions}>
            <AlertDialog.Close type="button">Cancel</AlertDialog.Close>
            <AlertDialog.Close type="button" className={styles.danger} onClick={onConfirm}>Reset run</AlertDialog.Close>
          </div>
        </AlertDialog.Popup>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}

export function WorkbenchSelect({ label, value, onChange, disabled, options }: Field & { options: Option[] }) {
  return (
    <div className={styles.field}>
      <span className={styles.label}>{label}</span>
      <Select.Root value={value} items={options} disabled={disabled} onValueChange={(next) => next !== null && onChange(next)}>
        <Select.Trigger type="button" className={styles.trigger} aria-label={label}>
          <Select.Value className={styles.value} placeholder="Choose an option" />
          <Select.Icon className={styles.arrow}><ChevronDown aria-hidden="true" /></Select.Icon>
        </Select.Trigger>
        <Select.Portal>
          <Select.Positioner className={styles.positioner} sideOffset={8} align="start" alignItemWithTrigger={false}>
            <Select.Popup className={styles.popup}>
              <Select.List className={styles.options}>
                {options.map((option) => (
                  <Select.Item className={styles.option} key={option.value} value={option.value}>
                    <div className={styles.optionCopy}>
                      <Select.ItemText>{option.label}</Select.ItemText>
                      {option.detail && <small aria-hidden="true">{option.detail}</small>}
                    </div>
                    <Select.ItemIndicator className={styles.indicator}><Check aria-hidden="true" /></Select.ItemIndicator>
                  </Select.Item>
                ))}
              </Select.List>
            </Select.Popup>
          </Select.Positioner>
        </Select.Portal>
      </Select.Root>
    </div>
  );
}

function normalizeTime(value: string, allowMidnight: boolean) {
  if (allowMidnight && value.trim() === "24:00") return "24:00";
  const match = value.trim().match(/^(\d{1,2}):([0-5]\d)$/);
  if (!match || Number(match[1]) > 23) return null;
  return `${match[1].padStart(2, "0")}:${match[2]}`;
}

function nearbyTimes(value: string) {
  const [hours, minutes] = value.split(":").map(Number);
  const pivot = Math.floor((hours * 60 + minutes) / 30) * 30;
  return Array.from({ length: 7 }, (_, index) => pivot + (index - 3) * 30)
    .filter((time) => time >= 0 && time < 1440)
    .map((time) => `${String(Math.floor(time / 60)).padStart(2, "0")}:${String(time % 60).padStart(2, "0")}`);
}

export function WorkbenchTime({ label, value, onChange, disabled, allowMidnight = false }: Field & { allowMidnight?: boolean }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(value);
  const [invalid, setInvalid] = useState(false);

  function choose(next: string) {
    const normalized = normalizeTime(next, allowMidnight);
    if (!normalized) {
      setInvalid(true);
      return;
    }
    onChange(normalized);
    setOpen(false);
  }

  return (
    <div className={`${styles.field} ${styles.timeField}`}>
      <span className={styles.label}>{label}</span>
      <Popover.Root open={open} onOpenChange={(next) => {
        if (next) {
          setDraft(value);
          setInvalid(false);
        }
        setOpen(next);
      }}>
        <Popover.Trigger type="button" className={`${styles.trigger} ${styles.timeTrigger}`} disabled={disabled} aria-label={`${label} time`}>
          <Clock3 aria-hidden="true" /> {value}
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Positioner className={styles.positioner} sideOffset={8} align="start">
            <Popover.Popup className={`${styles.popup} ${styles.timePopup}`}>
              <Popover.Title className={styles.timeTitle}>Set {label.toLowerCase()} time</Popover.Title>
              <div className={styles.timeEntry}>
                <input aria-label={`Enter ${label.toLowerCase()} time`} aria-invalid={invalid} value={draft} maxLength={5} placeholder="HH:MM" onChange={(event) => { setDraft(event.target.value); setInvalid(false); }} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); choose(draft); } }} />
                <button type="button" onClick={() => choose(draft)}>Apply</button>
              </div>
              {invalid && <p className={styles.error} role="alert">Enter a 24-hour time, such as 14:30.</p>}
              <div className={styles.presets} aria-label="Nearby times">
                {nearbyTimes(value).map((preset) => <button type="button" aria-pressed={value === preset} key={preset} onClick={() => choose(preset)}>{preset}</button>)}
              </div>
            </Popover.Popup>
          </Popover.Positioner>
        </Popover.Portal>
      </Popover.Root>
    </div>
  );
}
