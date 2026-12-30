# 036 — Product cards and shop links

[Plan and operator steps](plan.md) · [Tests](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md) · [Chat contract](../001-local-catalog-rag/contracts/chat.md)

When the chat shows products, each one appears as a card: picture, name, starting price, pack size and a button for every quick-commerce app that carries it. Winkies sells only through Blinkit, Zepto and Swiggy Instamart. The chat shows the products and opens those apps. It has no cart, order, delivery or stock feature.

- A card is built from the same saved product the answer already cites. The price and pack follow the project's allowed fields. Nothing is invented.
- Shop buttons come from the product's own public metadata, the same keys the customer site reads. Only https links on the platform's own domain and product path are kept. A link is displayed. It is never fetched.
- The picture is the thumbnail on the approved staging storage host, over https. The panel's content policy allows images from that host only.
- Buttons say "View on Blinkit", never "Buy now" or "In stock". The text does not talk about the shops' prices; the buttons open the shop, which shows its own price.
- "Where can I buy Choco Swiss Roll", "blinkit link of english tea cake" or "isko kahan se kharidun" after one product answer with that product's card. A product with no link says so and points to the Products page.
- A list shows its first line, up to four cards and the "…and N more not shown" line. The two Mini Swiss Rolls have no shop link today, so they show no buttons.
- A picture that fails to load disappears. The widget re-checks every card, picture and link and falls back to the plain list when anything is wrong.

## Long lists

A catalog list shows four cards under the heading "Showing 1–4 of 16 Winkies products:", the website link, and a **Show next 4** button. The button asks for an exact A–Z range ("show products 5 to 8"), so the service needs no memory of what was shown. A range outside the catalog, or wider than four, is not answered. The last page has no button. Typing "give me more product" shows the first page again until the follow-up context is available.

The whole price list ("give me price of this site") is paged the same way, lowest price first: "Prices of 16 Winkies products, lowest first. Showing 1–4:" and a **Show next 4** button that asks for "show prices 5 to 8". Each page is an exact slice of the same sorted list. A list narrowed by a limit, a range or a product word ("cake under 100") has no button.

## Chat window

Closing the panel only hides it. The conversation and its product reference stay until a **New chat** button is used or the tab closes. A question still waiting for its answer is dropped on close. Nothing is stored beyond the tab.
