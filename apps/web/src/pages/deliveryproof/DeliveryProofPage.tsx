import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";

type Order = { id: string; po_number: string; supplier_id: string; status: string };
type Shipment = {
  id: string;
  purchase_order_id: string;
  po_number: string;
  supplier_entity_id: string;
  shipment_number: string;
  status: string;
  dispatch_date: string;
  expected_delivery_date: string | null;
  tracking_number: string | null;
  tracking_url: string | null;
  shipment_method: string | null;
  total_shipped_quantity: string;
  events_count: number;
};
type CarrierEvent = {
  id: string;
  event_type: string;
  reported_delivery_timestamp: string;
  delivery_location: string | null;
  recipient_name: string | null;
  recipient_role: string | null;
  signature_present: boolean;
  electronic_acknowledgment: string | null;
  carrier_notes: string | null;
  source_reference: string;
  confidence: string;
};
type List<T> = { items: T[]; total: number; limit: number; offset: number };
const inputClass =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const cardClass =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const errorText = (cause: unknown, fallback: string) =>
  cause instanceof Error ? cause.message : fallback;
const statusNext: Record<string, string | undefined> = {
  planned: "dispatched",
  dispatched: "in_transit",
  delivery_attempted: "in_transit",
  exception: "in_transit",
};

export function DeliveryProofPage() {
  const { orgSlug = "" } = useParams();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const canManage = capabilities.has("delivery.manage");
  const canCapture = capabilities.has("delivery.capture");
  const [shipments, setShipments] = useState<List<Shipment> | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [events, setEvents] = useState<Record<string, CarrierEvent[]>>({});
  const [openShipment, setOpenShipment] = useState<string | null>(null);
  const [form, setForm] = useState({
    purchase_order_id: "",
    shipment_number: "",
    dispatch_date: new Date().toISOString().slice(0, 16),
    expected_delivery_date: "",
    tracking_number: "",
    tracking_url: "",
    shipment_method: "ground",
    total_shipped_quantity: "0",
    notes: "",
  });
  const [eventForm, setEventForm] = useState({
    event_type: "delivered",
    reported_delivery_timestamp: new Date().toISOString().slice(0, 16),
    source_reference: "",
    delivery_location: "",
    recipient_name: "",
    recipient_role: "",
    signature_present: false,
    electronic_acknowledgment: "",
    confidence: "high",
    carrier_notes: "",
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [shipmentResponse, orderResponse] = await Promise.all([
        apiClient.get<List<Shipment>>("/deliveryproof/shipments?limit=100&offset=0"),
        apiClient.get<{ items: Order[] }>("/deliveryproof/purchase-orders?limit=100"),
      ]);
      setShipments(shipmentResponse.data);
      setOrders(orderResponse.data.items);
    } catch (cause) {
      setError(errorText(cause, "Could not load delivery records."));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  const createShipment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy("create");
    setError(null);
    try {
      await apiClient.post("/deliveryproof/shipments", {
        ...form,
        dispatch_date: new Date(form.dispatch_date).toISOString(),
        expected_delivery_date: form.expected_delivery_date
          ? new Date(`${form.expected_delivery_date}T12:00:00`).toISOString()
          : null,
        tracking_number: form.tracking_number || null,
        tracking_url: form.tracking_url || null,
        shipment_method: form.shipment_method || null,
        notes: form.notes || null,
      });
      setForm({ ...form, shipment_number: "", tracking_number: "", tracking_url: "", notes: "" });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not create the shipment."));
    } finally {
      setBusy(null);
    }
  };

  const updateStatus = async (shipment: Shipment, status: string) => {
    setBusy(shipment.id);
    setError(null);
    try {
      await apiClient.post(`/deliveryproof/shipments/${shipment.id}/status`, { status });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not update shipment status."));
    } finally {
      setBusy(null);
    }
  };

  const toggleEvents = async (shipment: Shipment) => {
    if (openShipment === shipment.id) {
      setOpenShipment(null);
      return;
    }
    setOpenShipment(shipment.id);
    if (events[shipment.id]) return;
    setBusy(`events:${shipment.id}`);
    setError(null);
    try {
      const response = await apiClient.get<{ items: CarrierEvent[] }>(
        `/deliveryproof/shipments/${shipment.id}/events`,
      );
      setEvents((current) => ({ ...current, [shipment.id]: response.data.items }));
    } catch (cause) {
      setError(errorText(cause, "Could not load carrier events."));
    } finally {
      setBusy(null);
    }
  };

  const captureEvent = async (shipment: Shipment, event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(shipment.id);
    setError(null);
    try {
      await apiClient.post(`/deliveryproof/shipments/${shipment.id}/events`, {
        ...eventForm,
        reported_delivery_timestamp: new Date(eventForm.reported_delivery_timestamp).toISOString(),
        delivery_location: eventForm.delivery_location || null,
        recipient_name: eventForm.recipient_name || null,
        recipient_role: eventForm.recipient_role || null,
        electronic_acknowledgment: eventForm.electronic_acknowledgment || null,
        carrier_notes: eventForm.carrier_notes || null,
      });
      const response = await apiClient.get<{ items: CarrierEvent[] }>(
        `/deliveryproof/shipments/${shipment.id}/events`,
      );
      setEvents((current) => ({ ...current, [shipment.id]: response.data.items }));
      setEventForm({
        ...eventForm,
        source_reference: "",
        delivery_location: "",
        recipient_name: "",
        electronic_acknowledgment: "",
        carrier_notes: "",
      });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not capture the carrier event."));
    } finally {
      setBusy(null);
    }
  };

  if (loading) return <LoadingState label="Loading DeliveryProof" />;
  if (error && !shipments)
    return (
      <ErrorState
        title="DeliveryProof unavailable"
        description={error}
        onRetry={() => void load()}
      />
    );
  return (
    <PageFrame
      breadcrumb={[
        { label: "Workspace", to: `/t/${orgSlug}/dashboard` },
        { label: "DeliveryProof" },
      ]}
      title="DeliveryProof"
      description="Track supplier dispatches and preserve carrier delivery claims as evidence. Carrier reported delivery is separate from buyer receipt and acceptance."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <section className={`${cardClass} min-w-0`}>
          <div className="mb-4">
            <h2 className="text-lg font-semibold">Shipment timeline</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              {shipments?.total ?? 0} tracked shipments
            </p>
          </div>
          {shipments?.items.length ? (
            <div className="space-y-3">
              {shipments.items.map((shipment) => (
                <article
                  key={shipment.id}
                  className="rounded border border-[var(--color-border)] p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold">
                        {shipment.shipment_number}{" "}
                        <span className="font-normal text-[var(--color-text-secondary)]">
                          · PO {shipment.po_number}
                        </span>
                      </h3>
                      <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                        Dispatched {new Date(shipment.dispatch_date).toLocaleString()}
                        {shipment.expected_delivery_date
                          ? ` · Expected ${new Date(shipment.expected_delivery_date).toLocaleDateString()}`
                          : ""}
                      </p>
                      <p className="mt-1 text-sm">
                        Status:{" "}
                        <span className="capitalize">{shipment.status.replaceAll("_", " ")}</span>
                        {shipment.tracking_number ? ` · Tracking ${shipment.tracking_number}` : ""}
                      </p>
                      {shipment.tracking_url && (
                        <a
                          href={shipment.tracking_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-sm underline"
                        >
                          Carrier tracking link
                        </a>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {statusNext[shipment.status] && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy === shipment.id || capabilitiesLoading || !canManage}
                          onClick={() => void updateStatus(shipment, statusNext[shipment.status]!)}
                        >
                          {statusNext[shipment.status] === "dispatched"
                            ? "Mark dispatched"
                            : "Mark in transit"}
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void toggleEvents(shipment)}
                      >
                        {openShipment === shipment.id
                          ? "Hide evidence"
                          : `Carrier evidence (${shipment.events_count})`}
                      </Button>
                    </div>
                  </div>
                  {openShipment === shipment.id && (
                    <div className="mt-4 border-t border-[var(--color-border)] pt-4">
                      {events[shipment.id]?.length ? (
                        <ol className="mb-4 space-y-3">
                          {events[shipment.id].map((item) => (
                            <li
                              key={item.id}
                              className="rounded bg-[var(--color-surface-subtle)] p-3"
                            >
                              <div className="flex justify-between gap-3">
                                <strong className="capitalize">
                                  {item.event_type.replaceAll("_", " ")}
                                </strong>
                                <span className="text-xs">
                                  {new Date(item.reported_delivery_timestamp).toLocaleString()}
                                </span>
                              </div>
                              <p className="mt-1 text-sm">
                                {item.delivery_location || "Location not recorded"}
                                {item.recipient_name
                                  ? ` · reported recipient ${item.recipient_name}`
                                  : ""}
                                {item.signature_present ? " · signature reported" : ""}
                              </p>
                              <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                                Source {item.source_reference} · {item.confidence} confidence
                                {item.carrier_notes ? ` · ${item.carrier_notes}` : ""}
                              </p>
                            </li>
                          ))}
                        </ol>
                      ) : (
                        <p className="mb-4 text-sm text-[var(--color-text-secondary)]">
                          No carrier event claims recorded yet.
                        </p>
                      )}
                      <form
                        onSubmit={(event) => void captureEvent(shipment, event)}
                        className="grid gap-3 rounded bg-[var(--color-surface-subtle)] p-4 sm:grid-cols-2"
                      >
                        <h4 className="font-semibold sm:col-span-2">Capture carrier event claim</h4>
                        <label className="block text-sm">
                          Event type
                          <select
                            value={eventForm.event_type}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, event_type: event.target.value })
                            }
                            className={inputClass}
                          >
                            <option value="delivered">Delivered (carrier reported)</option>
                            <option value="delivery_attempted">Delivery attempted</option>
                            <option value="partial_delivery">Partial delivery</option>
                            <option value="refused">Refused</option>
                            <option value="exception">Exception</option>
                            <option value="returned">Returned</option>
                          </select>
                        </label>
                        <label className="block text-sm">
                          Reported timestamp
                          <input
                            required
                            type="datetime-local"
                            value={eventForm.reported_delivery_timestamp}
                            onChange={(event) =>
                              setEventForm({
                                ...eventForm,
                                reported_delivery_timestamp: event.target.value,
                              })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm">
                          Carrier reference
                          <input
                            required
                            maxLength={128}
                            value={eventForm.source_reference}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, source_reference: event.target.value })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm">
                          Location
                          <input
                            maxLength={255}
                            value={eventForm.delivery_location}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, delivery_location: event.target.value })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm">
                          Reported recipient
                          <input
                            maxLength={255}
                            value={eventForm.recipient_name}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, recipient_name: event.target.value })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm">
                          Recipient role
                          <input
                            maxLength={64}
                            value={eventForm.recipient_role}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, recipient_role: event.target.value })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm">
                          Confidence
                          <select
                            value={eventForm.confidence}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, confidence: event.target.value })
                            }
                            className={inputClass}
                          >
                            <option value="high">High</option>
                            <option value="medium">Medium</option>
                            <option value="low">Low</option>
                          </select>
                        </label>
                        <label className="flex items-center gap-2 pt-6 text-sm">
                          <input
                            type="checkbox"
                            checked={eventForm.signature_present}
                            onChange={(event) =>
                              setEventForm({
                                ...eventForm,
                                signature_present: event.target.checked,
                              })
                            }
                          />{" "}
                          Carrier reports signature
                        </label>
                        <label className="block text-sm sm:col-span-2">
                          Electronic acknowledgment
                          <input
                            maxLength={128}
                            value={eventForm.electronic_acknowledgment}
                            onChange={(event) =>
                              setEventForm({
                                ...eventForm,
                                electronic_acknowledgment: event.target.value,
                              })
                            }
                            className={inputClass}
                          />
                        </label>
                        <label className="block text-sm sm:col-span-2">
                          Carrier notes
                          <textarea
                            value={eventForm.carrier_notes}
                            onChange={(event) =>
                              setEventForm({ ...eventForm, carrier_notes: event.target.value })
                            }
                            className={inputClass}
                            rows={2}
                          />
                        </label>
                        <div className="sm:col-span-2">
                          <Button
                            size="sm"
                            type="submit"
                            disabled={busy === shipment.id || capabilitiesLoading || !canCapture}
                          >
                            {busy === shipment.id ? "Recording…" : "Record carrier claim"}
                          </Button>
                        </div>
                      </form>
                    </div>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
              No shipments yet. Create a shipment from an active purchase order.
            </p>
          )}
        </section>
        <form onSubmit={createShipment} className={`${cardClass} h-fit space-y-3`}>
          <div>
            <h2 className="text-lg font-semibold">Plan shipment</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Link supplier dispatch details to an active purchase order.
            </p>
          </div>
          <label className="block text-sm">
            Purchase order
            <select
              required
              value={form.purchase_order_id}
              onChange={(event) => setForm({ ...form, purchase_order_id: event.target.value })}
              className={inputClass}
            >
              <option value="">Choose purchase order</option>
              {orders.map((order) => (
                <option key={order.id} value={order.id}>
                  {order.po_number} · {order.status}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            Shipment number
            <input
              required
              maxLength={64}
              value={form.shipment_number}
              onChange={(event) => setForm({ ...form, shipment_number: event.target.value })}
              className={inputClass}
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm">
              Dispatch
              <input
                required
                type="datetime-local"
                value={form.dispatch_date}
                onChange={(event) => setForm({ ...form, dispatch_date: event.target.value })}
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Expected arrival
              <input
                type="date"
                value={form.expected_delivery_date}
                onChange={(event) =>
                  setForm({ ...form, expected_delivery_date: event.target.value })
                }
                className={inputClass}
              />
            </label>
          </div>
          <label className="block text-sm">
            Tracking number
            <input
              maxLength={128}
              value={form.tracking_number}
              onChange={(event) => setForm({ ...form, tracking_number: event.target.value })}
              className={inputClass}
            />
          </label>
          <label className="block text-sm">
            Carrier tracking URL
            <input
              type="url"
              maxLength={512}
              value={form.tracking_url}
              onChange={(event) => setForm({ ...form, tracking_url: event.target.value })}
              className={inputClass}
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm">
              Method
              <input
                maxLength={64}
                value={form.shipment_method}
                onChange={(event) => setForm({ ...form, shipment_method: event.target.value })}
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Shipped quantity
              <input
                type="number"
                min="0"
                step="any"
                value={form.total_shipped_quantity}
                onChange={(event) =>
                  setForm({ ...form, total_shipped_quantity: event.target.value })
                }
                className={inputClass}
              />
            </label>
          </div>
          <label className="block text-sm">
            Notes
            <textarea
              value={form.notes}
              onChange={(event) => setForm({ ...form, notes: event.target.value })}
              className={inputClass}
              rows={2}
            />
          </label>
          <Button
            type="submit"
            disabled={busy === "create" || capabilitiesLoading || !canManage || orders.length === 0}
          >
            {busy === "create" ? "Saving…" : "Plan shipment"}
          </Button>
          {!orders.length && (
            <p className="text-xs text-[var(--color-text-secondary)]">
              Create and submit a PO in{" "}
              <Link className="underline" to={`/t/${orgSlug}/procurement`}>
                PurchaseVerify
              </Link>{" "}
              first.
            </p>
          )}
        </form>
      </div>
    </PageFrame>
  );
}
