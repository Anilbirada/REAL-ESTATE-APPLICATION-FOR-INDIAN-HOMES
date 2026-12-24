"use client";

import Script from "next/script";

/**
 * RSR Universal AI Chatbot Platform — Indian Homes AI Property Assistant Widget Integration.
 * Renders ONLY when NEXT_PUBLIC_RSR_CHATBOT_URL is explicitly configured so production never
 * attempts broken localhost requests.
 */
export default function RsrChatbotWidget() {
  const rawUrl = (process.env.NEXT_PUBLIC_RSR_CHATBOT_URL || "").trim();
  if (!rawUrl) return null;

  const apiBase = rawUrl.replace(/\/$/, "");
  const botId =
    process.env.NEXT_PUBLIC_RSR_INDIAN_HOMES_BOT_ID ||
    "bot_indian_homes_property";

  return (
    <Script
      id="rsr-indian-homes-chatbot-widget"
      src={`${apiBase}/widget.js`}
      data-bot-id={botId}
      data-api-base={apiBase}
      strategy="afterInteractive"
    />
  );
}
