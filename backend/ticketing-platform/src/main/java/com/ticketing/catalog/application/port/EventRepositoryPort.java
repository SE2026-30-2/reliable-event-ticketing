package com.ticketing.catalog.application.port;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import com.ticketing.catalog.domain.model.Event;
import com.ticketing.catalog.domain.model.EventCategory;
import com.ticketing.catalog.domain.model.EventStatus;

public interface EventRepositoryPort {

    /** One page plus the total of the SAME predicate (data and count are never built separately). */
    record EventPage(List<Event> content, long totalElements) {
    }

    Event save(Event event);

    /** One statement for a set of ids (no per-id lookups); unknown ids are simply absent. */
    List<Event> findAllByEventIds(Collection<UUID> eventIds);

    Optional<Event> findByEventId(UUID eventId);

    /**
     * Lifecycle mutation lock ({@code FOR NO KEY UPDATE}). Must be the first access to this event in the
     * transaction (a stale persistence-context copy would bypass the guard) and must be taken before any
     * reservation, payment, ticket-type or coupon lock.
     */
    Optional<Event> lockForLifecycle(UUID eventId);

    /** Lifecycle-dependent operation lock ({@code FOR SHARE}); same ordering rules as {@link #lockForLifecycle}. */
    Optional<Event> lockShared(UUID eventId);

    List<Event> findAll();

    /** PUBLISHED events that have not ended, soonest first, optionally filtered by name/venue and category. */
    List<Event> searchPublic(String query, EventCategory category, Instant now, int limit);

    /** Same predicate as {@link #searchPublic}; ordered {@code startsAt ASC, id ASC}. */
    EventPage searchPublicPage(String query, EventCategory category, Instant now, int page, int size);

    /** Events managed by {@code ownerEmail} (case-insensitive), or every event when it is null; ordered {@code startsAt DESC, id DESC}. */
    EventPage searchManagePage(String ownerEmail, String query, EventStatus status, EventCategory category, int page, int size);

    List<Event> findByOrganizer(String organizerId);

    /**
     * ONE grouped statement: lowest price_cents among ticket types that still have stock (issued + reserved &lt; quota), per event.
     * Events with no such ticket type are absent from the map. Callers pass ids of events they are already allowed to show.
     */
    java.util.Map<UUID, Long> findMinAvailablePriceCents(Collection<UUID> eventIds);
}
