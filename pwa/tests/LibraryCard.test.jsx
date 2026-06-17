import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import LibraryCard from "../src/LibraryCard.jsx";

describe("LibraryCard", () => {
  it("shows JP and EN titles and fires open", () => {
    const onOpen = vi.fn();
    render(
      <LibraryCard
        titleJp="テスト二文"
        titleEn="Two Sentence Test"
        meta="stored offline"
        onOpen={onOpen}
      />,
    );
    expect(screen.getByText("テスト二文")).toBeTruthy();
    expect(screen.getByText("Two Sentence Test")).toBeTruthy();
    fireEvent.click(screen.getByText("テスト二文"));
    expect(onOpen).toHaveBeenCalled();
  });
});
