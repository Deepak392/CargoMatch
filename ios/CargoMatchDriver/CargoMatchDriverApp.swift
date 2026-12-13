import CoreLocation
import Foundation
import SwiftUI

@main
struct CargoMatchDriverApp: App {
    @StateObject private var trip = TripSharing()
    @State private var link = ""

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                Form {
                    Section("Driver assignment") {
                        SecureField("Private check-in link", text: $link)
                            .textContentType(.URL)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .disabled(trip.sharing)
                        Button("Load assignment") {
                            let invitation = link
                            link = ""
                            Task { await trip.load(invitation) }
                        }
                        .disabled(link.isEmpty || trip.loading || trip.sharing)
                        Text("Use your private link in Safari to check in and accept an offer. Then paste the same link here.")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                        if let driver = trip.driver { Text(driver) }
                    }

                    Section("Trip location") {
                        if trip.sharing {
                            Button("Stop sharing location", role: .destructive) { trip.stop() }
                        } else {
                            Button("Start sharing location") { trip.start() }
                                .disabled(!trip.ready || trip.loading)
                        }
                        Text(trip.message).foregroundStyle(.secondary)
                    }
                }
                .navigationTitle("CargoMatch Driver")
            }
        }
    }
}

@MainActor
private final class TripSharing: NSObject, ObservableObject, CLLocationManagerDelegate {
    @Published private(set) var ready = false
    @Published private(set) var loading = false
    @Published private(set) var sharing = false
    @Published private(set) var driver: String?
    @Published private(set) var message = "Load an accepted assignment to start sharing."

    private let location = CLLocationManager()
    private var invitation: Invitation?
    private var offer: String?
    private var tripSession: String?
    private var lastSent: Date?
    private var sending = false
    private var generation = UUID()

    override init() {
        super.init()
        location.delegate = self
        location.desiredAccuracy = kCLLocationAccuracyNearestTenMeters
        location.activityType = .automotiveNavigation
        location.pausesLocationUpdatesAutomatically = false
        location.showsBackgroundLocationIndicator = true
    }

    func load(_ link: String) async {
        loading = true
        defer { loading = false }
        invitation = nil
        offer = nil
        ready = false
        driver = nil
        do {
            let access = try Invitation(link)
            let data = try await access.request()
            let checkIn = try JSONDecoder().decode(CheckIn.self, from: data)
            invitation = access
            offer = checkIn.tracking_offer_id
            ready = offer != nil
            driver = checkIn.name
            message = ready ? "Start sharing to show your position to the customer during this trip."
                : "There is no accepted trip ready for tracking. Check in and accept the offer in Safari first."
        } catch {
            message = error.localizedDescription
        }
    }

    func start() {
        guard ready else { return }
        sharing = true
        tripSession = nil
        lastSent = nil
        generation = UUID()
        locationManagerDidChangeAuthorization(location)
    }

    func stop(message: String = "Location sharing stopped on this iPhone.") {
        location.stopUpdatingLocation()
        location.allowsBackgroundLocationUpdates = false
        generation = UUID()
        sharing = false
        self.message = message
        if let invitation, let offer, let tripSession {
            release(invitation, offer: offer, session: tripSession)
        }
        tripSession = nil
    }

    private func release(_ invitation: Invitation, offer: String, session: String) {
        Task {
            _ = try? await invitation.request("/tracking/stop", body: ["offer_id": offer, "session_id": session])
        }
    }

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        guard sharing else { return }
        switch manager.authorizationStatus {
        case .notDetermined:
            message = "Allow location access to start sharing."
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            manager.allowsBackgroundLocationUpdates = true
            manager.startUpdatingLocation()
            message = "Waiting for a precise GPS fix…"
        default:
            stop(message: "Allow CargoMatch Driver to use your location in iPhone Settings.")
        }
    }

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard sharing, !sending, let invitation, let offer, let fix = locations.last,
              abs(fix.timestamp.timeIntervalSinceNow) < 25,
              (0...300).contains(fix.horizontalAccuracy) else { return }
        if let lastSent, Date().timeIntervalSince(lastSent) < 12 { return }
        sending = true
        let current = generation
        let session = tripSession
        var body: [String: Any] = ["offer_id": offer, "lat": fix.coordinate.latitude, "lon": fix.coordinate.longitude,
                                   "accuracy_m": fix.horizontalAccuracy, "location_at": ISO8601DateFormatter().string(from: fix.timestamp)]
        if let session { body["session_id"] = session }

        Task {
            defer { sending = false }
            do {
                let data = try await invitation.request(session == nil ? "/tracking/start" : "/tracking/update", body: body)
                if session == nil {
                    let started = try JSONDecoder().decode(StartedTrip.self, from: data)
                    guard current == generation else {
                        release(invitation, offer: offer, session: started.session_id)
                        return
                    }
                    tripSession = started.session_id
                }
                guard current == generation else { return }
                lastSent = Date()
                message = "Sharing this trip’s location. Last update \(Date.now.formatted(date: .omitted, time: .standard))."
            } catch {
                guard current == generation else { return }
                if let destination = error as? DestinationError, case .http(let status, _) = destination,
                   [401, 403, 404, 409].contains(status) {
                    ready = false
                    stop(message: error.localizedDescription)
                } else {
                    message = "The last update failed. CargoMatch will try again with the next GPS fix."
                    lastSent = Date()
                }
            }
        }
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        if sharing { message = "Waiting for a usable location. Check that Precise Location is enabled." }
    }
}

private struct CheckIn: Decodable {
    let name: String
    let tracking_offer_id: String?
}

private struct StartedTrip: Decodable { let session_id: String }

private enum DestinationError: LocalizedError {
    case link
    case http(Int, String)

    var errorDescription: String? {
        switch self {
        case .link: return "Paste the complete HTTPS driver check-in link from your coordinator."
        case .http(_, let message): return message
        }
    }
}

private struct Invitation {
    private let endpoint: URL
    private let token: String
    private static let connection = URLSession(configuration: .ephemeral, delegate: RejectRedirects(), delegateQueue: nil)

    init(_ link: String) throws {
        guard var parts = URLComponents(string: link.trimmingCharacters(in: .whitespacesAndNewlines)),
              parts.scheme == "https", parts.host?.isEmpty == false, parts.user == nil, parts.password == nil,
              parts.path == "/driver/check-in", parts.query == nil, let token = parts.fragment,
              token.range(of: "^[A-Za-z0-9_-]{43}$", options: .regularExpression) != nil else { throw DestinationError.link }
        parts.path = "/api/v1/driver/check-in"
        parts.fragment = nil
        guard let endpoint = parts.url else { throw DestinationError.link }
        self.endpoint = endpoint
        self.token = token
    }

    func request(_ suffix: String = "", body: [String: Any]? = nil) async throws -> Data {
        guard let url = URL(string: endpoint.absoluteString + suffix) else { throw DestinationError.link }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        if let body {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, response) = try await Self.connection.data(for: request)
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(status) else {
            let envelope = try? JSONDecoder().decode(FailureEnvelope.self, from: data)
            throw DestinationError.http(status, envelope?.error.message ?? "CargoMatch could not complete the request.")
        }
        return data
    }
}

private struct FailureEnvelope: Decodable {
    struct Failure: Decodable { let message: String }
    let error: Failure
}

private final class RejectRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
