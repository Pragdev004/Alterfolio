import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef, useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { OtpInput, type OtpHandle } from "./OtpInput";

function Harness({ onChange = () => {}, handle }: { onChange?: (v: string) => void; handle?: React.Ref<OtpHandle> }) {
  const [code, setCode] = useState("");
  return (
    <>
      <OtpInput ref={handle} onChange={(v) => { setCode(v); onChange(v); }} />
      <output data-testid="code">{code}</output>
    </>
  );
}

const cells = () => screen.getAllByRole("textbox") as HTMLInputElement[];
const code = () => screen.getByTestId("code").textContent;

describe("the six-digit code input", () => {
  it("is one labelled group of six single-digit fields, the first of which accepts a code from the keyboard or an SMS", () => {
    render(<Harness />);
    expect(screen.getByRole("group", { name: "6-digit code" })).toBeInTheDocument();
    expect(cells()).toHaveLength(6);
    expect(cells().map((c) => c.getAttribute("aria-label"))).toEqual(["Digit 1 of 6", "Digit 2 of 6", "Digit 3 of 6", "Digit 4 of 6", "Digit 5 of 6", "Digit 6 of 6"]);
    expect(cells()[0]).toHaveAttribute("autocomplete", "one-time-code");
    for (const c of cells()) expect(c).toHaveAttribute("inputmode", "numeric");
  });

  it("moves to the next field after each digit and reports the joined code", async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    await userEvent.click(cells()[0]!);
    await userEvent.keyboard("4829");
    expect(code()).toBe("4829");
    expect(cells()[4]).toHaveFocus();
    expect(onChange).toHaveBeenLastCalledWith("4829");
    await userEvent.keyboard("13");
    expect(code()).toBe("482913");
  });

  it("ignores anything that is not a digit", async () => {
    render(<Harness />);
    await userEvent.click(cells()[0]!);
    await userEvent.keyboard("a-4 b2");
    expect(code()).toBe("42");
  });

  it("Backspace on an empty field steps back and clears the one before", async () => {
    render(<Harness />);
    await userEvent.click(cells()[0]!);
    await userEvent.keyboard("482");
    expect(cells()[3]).toHaveFocus();
    await userEvent.keyboard("{Backspace}");
    expect(code()).toBe("48");
    expect(cells()[2]).toHaveFocus();
    await userEvent.keyboard("{Backspace}");
    expect(code()).toBe("4");
  });

  it("the arrow keys move between fields", async () => {
    render(<Harness />);
    await userEvent.click(cells()[2]!);
    await userEvent.keyboard("{ArrowLeft}");
    expect(cells()[1]).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(cells()[3]).toHaveFocus();
  });

  it("a pasted code fills every field, however it is spaced, wherever it lands", async () => {
    render(<Harness />);
    await userEvent.click(cells()[3]!);
    await userEvent.paste("482 913");
    expect(code()).toBe("482913");
    expect(cells().map((c) => c.value).join("")).toBe("482913");
  });

  it("a short paste fills from the field it lands in, and extra digits are dropped", async () => {
    render(<Harness />);
    await userEvent.click(cells()[2]!);
    await userEvent.paste("12");
    expect(cells().map((c) => c.value)).toEqual(["", "", "1", "2", "", ""]);
    await userEvent.click(cells()[0]!);
    await userEvent.paste("1234567890");
    expect(code()).toBe("123456");
  });

  it("a code dropped into the first field by an autofill spreads across all six", async () => {
    render(<Harness />);
    const first = cells()[0]!;
    first.focus();
    await userEvent.paste("738201");
    expect(code()).toBe("738201");
  });

  it("clear() empties the fields and puts the cursor back on the first", async () => {
    const handle = createRef<OtpHandle>();
    render(<Harness handle={handle} />);
    await userEvent.click(cells()[0]!);
    await userEvent.keyboard("123456");
    act(() => handle.current!.clear());
    expect(code()).toBe("");
    await vi.waitFor(() => expect(cells()[0]).toHaveFocus());
    expect(cells().every((c) => c.value === "")).toBe(true);
  });

  it("can be disabled and marked invalid for assistive technology", () => {
    render(<OtpInput onChange={() => {}} disabled invalid />);
    for (const c of cells()) {
      expect(c).toBeDisabled();
      expect(c).toHaveAttribute("aria-invalid", "true");
    }
  });
});
