"use client";

import { Empty, Typography } from "antd";

interface PlaceholderPanelProps {
  title: string;
  description: string;
}

export function PlaceholderPanel({ title, description }: PlaceholderPanelProps) {
  return (
    <div style={{ padding: "48px 0" }}>
      <Empty
        description={
          <span>
            <Typography.Text strong>{title}</Typography.Text>
            <br />
            <Typography.Text type="secondary">{description}</Typography.Text>
          </span>
        }
      />
    </div>
  );
}
